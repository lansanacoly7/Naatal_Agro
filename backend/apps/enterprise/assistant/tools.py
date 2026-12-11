"""
Outils de LECTURE de l'assistant. Chacun ne lit que l'exploitation du compte connecté et réutilise les mêmes calculs
que les écrans (``services``) : l'assistant et le tableau de bord ne peuvent pas se contredire.

Les graphiques sont construits ici, à partir des données : le modèle choisit lesquels montrer, il ne fournit jamais
les valeurs.
"""
import datetime
from collections import defaultdict
from dataclasses import dataclass, field

from django.db.models import Count, Q, Sum

from apps.agriculture.models import Crop
from apps.finances.categories import CATEGORY_CHOICES, CATEGORY_LABELS
from apps.finances.models import Sale, Transaction

from .. import services
from ..extras import budget_rows, farm_weather
from ..models import Employee, Equipment, PayrollPayment, Plot
from . import common, rag

MAX_ROWS = 15
CROP_STATUS = [('active', 'en cours'), ('harvested', 'récolté')]


@dataclass
class Context:
    farm: object
    today: datetime.date
    start: datetime.date
    end: datetime.date
    passages: list = field(default_factory=list)   # [(ref, Passage)]
    charts: list = field(default_factory=list)

    def cite(self, passage):
        for ref, known in self.passages:
            if known.key == passage.key:
                return ref
        ref = f"S{len(self.passages) + 1}"
        self.passages.append((ref, passage))
        return ref

    def bars(self, title, rows, unit='FCFA'):
        rows = [{'label': str(label), 'value': round(float(value))} for label, value in rows if value is not None]
        if len(rows) < 2:
            return None
        return self._chart({'type': 'bars', 'title': title, 'unit': unit, 'rows': rows[:12]})

    def lines(self, title, data, series, unit='FCFA'):
        if len(data) < 2:
            return None
        return self._chart({'type': 'lines', 'title': title, 'unit': unit, 'data': data, 'series': series})

    def _chart(self, chart):
        chart['id'] = f"g{len(self.charts) + 1}"
        self.charts.append(chart)
        return chart['id']

    def period(self, args):
        start = common.date(args, 'debut', self.start, 'La date de début')
        end = common.date(args, 'fin', self.end, 'La date de fin')
        if start > end:
            raise common.ArgError("La date de début doit précéder la date de fin.")
        if (end - start).days > 366 * 5:
            raise common.ArgError("Période trop longue (5 ans au maximum).")
        return start, end


def _limit(args, default=8):
    try:
        return max(1, min(MAX_ROWS, int(args.get('limite') or default)))
    except (TypeError, ValueError):
        return default


def _round(value):
    return None if value is None else round(float(value))


def _span(start, end):
    return f"{start.isoformat()} au {end.isoformat()}"


def synthese(ctx, args):
    """Chiffre d'affaires, dépenses et bénéfice d'une période, éventuellement d'une parcelle ou d'une culture."""
    start, end = ctx.period(args)
    plot = crop = None
    if args.get('parcelle'):
        plot = common.find_one(ctx.farm.plots.prefetch_related('crops'), 'name', args['parcelle'], 'Parcelle')
    if args.get('culture'):
        crop = common.find_one(Crop.objects.filter(user=ctx.farm.owner), 'name', args['culture'], 'Culture')
    user, crops = ctx.farm.owner, services.scope_crop_ids(plot, crop)
    current = services.finance_totals(user, start, end, crops)
    previous = services.finance_totals(user, *services.previous_period(start, end), crops)
    categories = services.expenses_by_category(user, start, end, crops)
    monthly = services.monthly_series(user, start, end, crops)
    area = plot.area_ha if plot else (crop.area_size if crop else services.total_area(ctx.farm))
    return {
        'periode': _span(start, end),
        'filtre': (plot or crop).name if (plot or crop) else 'toute l\'exploitation',
        'surface_ha': _round(area),
        'chiffre_affaires': _round(current['revenue']),
        'depenses': _round(current['expenses']),
        'benefice_net': _round(current['net_profit']),
        'marge_nette_pct': current['net_margin_pct'],
        'benefice_par_ha': _round(services.ratio(current['net_profit'], area)),
        'periode_precedente': {'chiffre_affaires': _round(previous['revenue']), 'depenses': _round(previous['expenses']),
                               'benefice_net': _round(previous['net_profit'])},
        'evolution_pct': {k: services.change(current[k], previous[k]) for k in ('revenue', 'expenses', 'net_profit')},
        'depenses_par_categorie': {r['label']: _round(r['amount']) for r in categories},
        'mois_par_mois': [[m['label'], _round(m['revenue']), _round(m['expenses'])] for m in monthly[-12:]],
        'graphiques': {k: v for k, v in {
            ctx.lines('Revenus et dépenses par mois',
                      [{'label': m['label'], 'revenue': m['revenue'], 'expenses': m['expenses']} for m in monthly],
                      [{'key': 'revenue', 'name': 'Revenus'}, {'key': 'expenses', 'name': 'Dépenses'}]): 'évolution par mois',
            ctx.bars('Dépenses par catégorie', [(r['label'], r['amount']) for r in categories]): 'dépenses par catégorie',
        }.items() if k},
    }


_SORTS = {'benefice': ('profit', 'Bénéfice', 'FCFA'), 'benefice_ha': ('profit_per_ha', 'Bénéfice par hectare', 'FCFA/ha'),
          'revenu': ('revenue', 'Revenus', 'FCFA'), 'couts': ('costs', 'Coûts', 'FCFA'),
          'surface': ('area_ha', 'Surface', 'ha')}


def _ranked(rows, args):
    key, label, unit = _SORTS.get(args.get('tri'), _SORTS['benefice'])
    known = [r for r in rows if r.get(key) is not None]
    known.sort(key=lambda r: r[key], reverse=args.get('ordre') != 'asc')
    return known[:_limit(args)], key, label, unit


def parcelles(ctx, args):
    start, end = ctx.period(args)
    rows = services.plots_overview(ctx.farm, start, end)
    if args.get('recherche'):
        rows = [r for r in rows if common.matches(args['recherche'], r['name'], r['soil_type'], r['irrigation'])]
    top, key, label, unit = _ranked(rows, args)
    return {
        'periode': _span(start, end),
        'nombre': len(rows),
        'surface_totale_ha': round(sum(r['area_ha'] for r in rows), 1),
        'classement_par': label,
        'parcelles': [{'nom': r['name'], 'ha': r['area_ha'], 'sol': r['soil_type'], 'irrigation': r['irrigation'],
                       'revenu': _round(r['revenue']), 'couts': _round(r['costs']), 'benefice': _round(r['profit']),
                       'benefice_par_ha': _round(r['profit_per_ha']), 'employes': r['employees_count']} for r in top],
        'graphiques': {g: label for g in [ctx.bars(f"{label} par parcelle", [(r['name'], r[key]) for r in top], unit)] if g},
    }


def cultures(ctx, args):
    start, end = ctx.period(args)
    rows = services.crops_overview(ctx.farm.owner, start, end, ctx.today)
    status = common.choice(args, 'statut', CROP_STATUS, label='Statut')
    if status:
        rows = [r for r in rows if r['status'] == status]
    if args.get('recherche'):
        rows = [r for r in rows if common.matches(args['recherche'], r['name'], r['crop_type'])]
    families = defaultdict(lambda: [0, 0.0, 0.0, 0.0])
    for r in rows:
        f = families[r['crop_type']]
        f[0] += 1
        f[1] += r['area_ha'] or 0
        f[2] += r['revenue'] or 0
        f[3] += r['profit'] or 0
    ordered = sorted(families.items(), key=lambda kv: kv[1][3], reverse=True)
    top, key, label, unit = _ranked(rows, args)
    return {
        'periode': _span(start, end),
        'nombre_de_cycles': len(rows),
        'par_espece': [{'espece': k, 'cycles': v[0], 'ha': round(v[1], 1), 'revenu': round(v[2]), 'benefice': round(v[3])}
                       for k, v in ordered[:10]],
        'cycles': [{'nom': r['name'], 'statut': r['status'], 'ha': r['area_ha'], 'recolte_prevue': r['expected_harvest_date'],
                    'benefice': _round(r['profit']), 'benefice_par_ha': _round(r['profit_per_ha'])} for r in top[:6]],
        'graphiques': {k: v for k, v in {
            ctx.bars('Bénéfice par espèce cultivée', [(k, v[3]) for k, v in ordered]): 'bénéfice par espèce',
            ctx.bars('Surface par espèce cultivée', [(k, v[1]) for k, v in sorted(ordered, key=lambda kv: -kv[1][1])],
                     'ha'): 'surface par espèce',
        }.items() if k},
    }


def employes(ctx, args):
    qs = Employee.objects.filter(farm=ctx.farm).select_related('plot')
    active = args.get('actifs', True) not in (False, 'false', 'non')
    people = [e for e in qs.filter(is_active=active)]
    if args.get('recherche'):
        people = [e for e in people if common.matches(args['recherche'], e.full_name, e.position,
                                                      e.get_contract_type_display(), e.plot.name if e.plot else '')]
    people.sort(key=lambda e: float(e.monthly_cost or 0), reverse=args.get('ordre') != 'asc')
    positions = defaultdict(lambda: [0, 0.0])
    for e in people:
        positions[e.position][0] += 1
        positions[e.position][1] += float(e.monthly_cost or 0)
    ordered = sorted(positions.items(), key=lambda kv: -kv[1][0])
    return {
        'nombre': len(people),
        'actifs': active,
        'masse_salariale_mensuelle': round(sum(float(e.monthly_cost or 0) for e in people)),
        'cout_mensuel_non_calculable_pour': sum(1 for e in people if e.monthly_cost is None),
        'par_poste': [{'poste': k, 'nombre': v[0], 'cout_mensuel': round(v[1])} for k, v in ordered[:12]],
        'liste_classee_par_salaire': [{'nom': e.full_name, 'poste': e.position, 'contrat': e.get_contract_type_display(),
                   'salaire': _round(e.pay_rate), 'base': 'par jour' if e.pay_basis == 'daily' else 'par mois',
                   'parcelle': e.plot.name if e.plot else None} for e in people[:_limit(args)]],
        'graphiques': {k: v for k, v in {
            ctx.bars('Employés par poste', [(k, v[0]) for k, v in ordered], 'personnes'): 'effectif par poste',
            ctx.bars('Coût mensuel par poste', [(k, v[1]) for k, v in sorted(ordered, key=lambda kv: -kv[1][1])]): 'coût par poste',
        }.items() if k},
    }


def paie(ctx, args):
    start, end = ctx.period(args)
    payments = PayrollPayment.objects.filter(farm=ctx.farm, date__gte=start, date__lte=end)
    name = None
    if args.get('employe'):
        employee = common.find_one(Employee.objects.filter(farm=ctx.farm), 'full_name', args['employe'], 'Employé')
        payments, name = payments.filter(employee=employee), employee.full_name
    totals = payments.aggregate(total=Sum('amount'), count=Count('id'))
    return {
        'periode': _span(start, end),
        'employe': name,
        'total_verse': _round(totals['total'] or 0),
        'nombre_de_versements': totals['count'],
        'derniers': [{'date': p.date.isoformat(), 'employe': p.employee.full_name, 'montant': _round(p.amount),
                      'periode': p.period_label} for p in payments.select_related('employee')[:_limit(args, 6)]],
    }


def materiel(ctx, args):
    items = list(Equipment.objects.filter(farm=ctx.farm).prefetch_related('maintenance_records'))
    if args.get('recherche'):
        items = [e for e in items if common.matches(args['recherche'], e.name, e.get_equipment_type_display())]
    condition = common.choice(args, 'etat', Equipment.CONDITION_CHOICES, label='État')
    if condition:
        items = [e for e in items if e.condition == condition]
    items.sort(key=lambda e: e.next_maintenance_date or datetime.date.max)
    by_condition = defaultdict(int)
    for e in items:
        by_condition[e.get_condition_display()] += 1
    return {
        'nombre': len(items),
        'par_etat': dict(by_condition),
        'entretiens_en_retard': sum(1 for e in items if e.next_maintenance_date and e.next_maintenance_date < ctx.today),
        'liste_par_date_d_entretien': [{
            'nom': e.name, 'type': e.get_equipment_type_display(), 'etat': e.get_condition_display(),
            'prochain_entretien': e.next_maintenance_date.isoformat() if e.next_maintenance_date else None,
            'total_entretiens': _round(sum(m.cost for m in e.maintenance_records.all()))} for e in items[:_limit(args, 10)]],
    }


def stock(ctx, args):
    items = services.stock_overview(ctx.farm.owner)['items']
    if args.get('recherche'):
        items = [i for i in items if common.matches(args['recherche'], i['name'])]
    items.sort(key=lambda i: not i['alert'])
    return {'nombre_articles': len(items), 'en_alerte': sum(1 for i in items if i['alert']),
            'articles': [{'nom': i['name'], 'quantite': i['quantity'], 'unite': i['unit'], 'alerte': i['alert'], 'seuil': i['min_quantity']}
                         for i in items[:25]]}


def achats(ctx, args):
    start, end = ctx.period(args)
    qs = ctx.farm.purchases.filter(date__gte=start, date__lte=end).select_related('supplier')
    rows = [p for p in qs if not args.get('recherche')
            or common.matches(args['recherche'], p.item_name, p.supplier.name if p.supplier else '')]
    by_supplier = defaultdict(float)
    for p in rows:
        by_supplier[p.supplier.name if p.supplier else 'Non précisé'] += float(p.amount)
    ordered = sorted(by_supplier.items(), key=lambda kv: -kv[1])
    chart = ctx.bars('Achats par fournisseur', ordered)
    return {
        'periode': _span(start, end),
        'total': round(sum(by_supplier.values())),
        'nombre': len(rows),
        'par_fournisseur': {k: round(v) for k, v in ordered[:8]},
        'derniers': [{'date': p.date.isoformat(), 'article': p.item_name, 'quantite': p.quantity, 'unite': p.unit,
                      'montant': _round(p.amount), 'fournisseur': p.supplier.name if p.supplier else None}
                     for p in rows[:_limit(args, 6)]],
        'fournisseurs': [{'nom': s.name, 'telephone': s.phone, 'vend': s.products} for s in ctx.farm.suppliers.all()[:12]],
        'graphiques': {chart: 'achats par fournisseur'} if chart else {},
    }


def taches(ctx, args):
    qs = ctx.farm.tasks.select_related('employee', 'plot')
    if not args.get('terminees'):
        qs = qs.exclude(status='done')
    rows = [t for t in qs if not args.get('recherche') or common.matches(
        args['recherche'], t.title, t.employee.full_name if t.employee else '', t.plot.name if t.plot else '')]
    return {
        'nombre': len(rows),
        'en_retard': sum(1 for t in rows if t.due_date < ctx.today and t.status != 'done'),
        'taches': [{'titre': t.title, 'pour_le': t.due_date.isoformat(), 'statut': t.get_status_display(),
                    'urgente': t.priority == 'high', 'employe': t.employee.full_name if t.employee else None,
                    'parcelle': t.plot.name if t.plot else None} for t in rows[:_limit(args, 12)]],
    }


def factures(ctx, args):
    rows = list(ctx.farm.invoices.all())
    unpaid = [i for i in rows if not i.paid_date]
    return {
        'nombre': len(rows),
        'impayees': len(unpaid),
        'montant_impaye': _round(sum((i.total for i in unpaid), 0)),
        'en_retard': sum(1 for i in unpaid if i.due_date < ctx.today),
        'liste_impayees': [{'numero': i.number, 'client': i.client_name, 'telephone': i.client_phone,
                            'montant': _round(i.total), 'echeance': i.due_date.isoformat()} for i in unpaid[:10]],
    }


def budget(ctx, args):
    try:
        year = int(args.get('annee') or ctx.today.year)
    except (TypeError, ValueError):
        year = ctx.today.year
    rows = budget_rows(ctx.farm, year)
    return {'annee': year, 'lignes': [{'categorie': r['label'], 'prevu': r['planned'], 'depense': _round(r['spent']),
                                       'consomme_pct': r['used_pct']} for r in rows]}


def meteo(ctx, args):
    zones = farm_weather(ctx.farm)[:3]
    return {'zones': [{'parcelles': z['plots'][:5], 'disponible': z['available'],
                       'maintenant': z.get('current', {}).get('description'),
                       'temperature': z.get('current', {}).get('temperature'),
                       'jours': [[d['date'], d['description'], d['temperature_max'], d['rainfall']]
                                 for d in z.get('forecast', [])],
                       'conseils': z.get('advice', [])} for z in zones]}


def depenses_et_revenus(ctx, args):
    """Détail des écritures : « combien en gasoil ? », « les dernières dépenses d'engrais »."""
    start, end = ctx.period(args)
    income = str(args.get('type', 'depense')).startswith(('rev', 'inc', 'rec'))
    qs = Transaction.objects.filter(user=ctx.farm.owner, date__gte=start, date__lte=end,
                                    transaction_type='income' if income else 'expense')
    category = None if income else common.choice(args, 'categorie', CATEGORY_CHOICES, label='Catégorie')
    if category:
        qs = qs.filter(category=category)
    for word in str(args.get('recherche') or '').split():
        qs = qs.filter(Q(description__icontains=word.rstrip('s')))
    totals = qs.aggregate(total=Sum('amount'), count=Count('id'))
    rows = qs.order_by().values('category').annotate(total=Sum('amount')).order_by('-total')
    by_category = [(CATEGORY_LABELS.get(r['category'], 'Sans catégorie'), r['total']) for r in rows]
    result = {
        'periode': _span(start, end),
        'type': 'revenus' if income else 'dépenses',
        'total': _round(totals['total'] or 0),
        'nombre': totals['count'],
        'dernieres': [{'date': t.date.isoformat(), 'libelle': t.description, 'montant': _round(t.amount)}
                      for t in qs.order_by('-date', '-created_at')[:_limit(args, 6)]],
    }
    if not income:
        result['par_categorie'] = {label: _round(total) for label, total in by_category}
        chart = ctx.bars('Dépenses par catégorie', by_category)
        if chart:
            result['graphiques'] = {chart: 'dépenses par catégorie'}
    return result


def ventes(ctx, args):
    start, end = ctx.period(args)
    qs = Sale.objects.filter(Q(user=ctx.farm.owner) | Q(crop__user=ctx.farm.owner), date__gte=start, date__lte=end)
    if args.get('recherche'):
        for word in str(args['recherche']).split():
            word = word.rstrip('s')
            qs = qs.filter(Q(product_name__icontains=word) | Q(buyer__icontains=word) | Q(crop__crop_type__icontains=word))
    qs = qs.select_related('crop')
    products, buyers, total, count = defaultdict(float), defaultdict(float), 0.0, 0
    for sale in qs:
        amount = sale.total_revenue
        total += amount
        count += 1
        products[sale.crop.crop_type if sale.crop else (sale.product_name or 'Autre')] += amount
        buyers[sale.buyer or 'Non renseigné'] += amount
    top_products = sorted(products.items(), key=lambda kv: -kv[1])
    top_buyers = sorted(buyers.items(), key=lambda kv: -kv[1])
    return {
        'periode': _span(start, end),
        'total': round(total),
        'nombre_de_ventes': count,
        'par_produit': {k: round(v) for k, v in top_products[:8]},
        'meilleurs_clients': {k: round(v) for k, v in top_buyers[:6]},
        'dernieres': [{'date': s.date.isoformat(), 'produit': s.product_name or (s.crop.name if s.crop else ''),
                       'quantite': s.quantity_sold, 'prix_unitaire': _round(s.price_per_unit), 'client': s.buyer}
                      for s in qs.order_by('-date')[:5]],
        'graphiques': {k: v for k, v in {
            ctx.bars('Ventes par produit', top_products): 'ventes par produit',
            ctx.bars('Ventes par client', top_buyers): 'ventes par client',
        }.items() if k},
    }


def a_venir(ctx, args):
    """Ce qui demande de l'attention : alertes, récoltes proches, entretiens."""
    data = services.overview(ctx.farm, ctx.start, ctx.end, today=ctx.today)
    equipment = data['equipment']
    return {
        'nombre_alertes': len(data['alerts']),
        'alertes': [a['message'] for a in data['alerts'][:15]],
        'recoltes_30_jours': [{'culture': h['name'], 'dans_jours': h['days'], 'ha': h['area_ha']}
                              for h in data['upcoming_harvests'][:10]],
        'entretiens_en_retard': [{'materiel': e['name'], 'prevu_le': e['next_maintenance_date']}
                                 for e in equipment['maintenance_overdue'][:10]],
        'entretiens_30_jours': [{'materiel': e['name'], 'le': e['next_maintenance_date']}
                                for e in equipment['maintenance_upcoming'][:10]],
    }


def chercher(ctx, args):
    """Recherche dans les fiches techniques et les documents importés."""
    query = common.text(args, 'requete', 'la recherche')
    found = rag.search(ctx.farm, query, limit=5)
    if not found:
        return {'resultat': "Rien trouvé dans les fiches ni dans les documents importés."}
    return {'extraits': [{'ref': ctx.cite(p), 'titre': p.title, 'texte': p.text[:600]} for p in found]}


def documents(ctx, args):
    docs = ctx.farm.documents.all()
    return {'nombre': docs.count(),
            'documents': [{'titre': d.title, 'type': d.get_kind_display(), 'importe_le': d.created_at.date().isoformat()}
                          for d in docs[:20]]}


# Nom -> (fonction, description donnée au modèle)
TOOLS = {
    'synthese': (synthese, "chiffre d'affaires, dépenses, bénéfice, évolution, catégories, mois par mois. args: debut, fin, parcelle, culture"),
    'parcelles': (parcelles, "classement des parcelles. args: tri (benefice|benefice_ha|revenu|couts|surface), ordre (desc|asc), recherche, limite, debut, fin"),
    'cultures': (cultures, "cultures par espèce et par cycle. args: tri, ordre, recherche, statut (active|harvested), limite, debut, fin"),
    'employes': (employes, "personnel, postes, salaires. liste triée du mieux payé au moins payé. args: recherche (nom, poste ou parcelle), actifs (true|false), ordre (desc|asc), limite"),
    'paie': (paie, "salaires versés. args: employe, debut, fin"),
    'materiel': (materiel, "matériel, état, prochains entretiens. args: recherche, etat (bon|moyen|panne|hors_service), limite"),
    'stock': (stock, "stock d'intrants et de produits. args: recherche"),
    'achats': (achats, "achats et fournisseurs (noms, téléphones). args: recherche (article ou fournisseur), debut, fin"),
    'taches': (taches, "planning : tâches à faire, qui, où, pour quand. args: recherche (titre, employé ou parcelle), terminees (true pour les inclure)"),
    'factures': (factures, "factures clients, impayés et retards. sans args"),
    'budget': (budget, "budget prévu et dépensé par catégorie. args: annee"),
    'meteo': (meteo, "météo réelle et prévisions sur les parcelles. sans args"),
    'depenses_et_revenus': (depenses_et_revenus, "détail des écritures. args: type (depense|revenu), categorie (" + '|'.join(c for c, _ in CATEGORY_CHOICES) + "), recherche (mot du libellé), debut, fin"),
    'ventes': (ventes, "ventes par produit et par client. args: recherche, debut, fin"),
    'a_venir': (a_venir, "alertes, récoltes et entretiens à venir. sans args"),
    'chercher': (chercher, "fiches techniques agronomiques et documents importés (factures, contrats, analyses). args: requete"),
    'documents': (documents, "liste des documents importés. sans args"),
}


def run(ctx, name, args):
    """Exécute un outil ; une erreur est renvoyée au modèle sous forme de texte pour qu'il corrige sa demande."""
    if name not in TOOLS:
        return {'erreur': f"Outil inconnu : {name}"}
    try:
        return TOOLS[name][0](ctx, args if isinstance(args, dict) else {})
    except common.ArgError as exc:
        return {'erreur': str(exc)}
