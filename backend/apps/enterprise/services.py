"""
Calcul des indicateurs d'une exploitation, sur une période.

Règles :
- toutes les lectures sont filtrées sur le propriétaire de l'exploitation (``farm.owner``) : aucune donnée d'un autre
  compte ne peut entrer dans un total ;
- une valeur qu'on ne peut pas calculer (division par zéro, donnée absente) vaut ``None`` (« non calculable »),
  jamais ``0`` ;
- chiffre d'affaires = ventes (``Sale``) + autres revenus saisis (``Transaction`` de revenu non liée à une vente),
  comme ``finances.FinancialSummaryView`` ; dépenses = ``Transaction`` de dépense (elles incluent déjà les activités,
  les salaires versés et les entretiens).
"""
import datetime
from collections import defaultdict
from decimal import Decimal

from django.db.models import Count, ExpressionWrapper, F, FloatField, Q, Sum

from apps.agriculture.models import Crop, Harvest
from apps.finances.categories import CATEGORY_LABELS
from apps.finances.models import Sale, Transaction

from .models import Employee, Equipment, MaintenanceRecord, PayrollPayment

UPCOMING_DAYS = 30
MONTHS_FR = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']
_TONNE_UNITS = {'t', 'tonne', 'tonnes'}
_KG_UNITS = {'kg', 'kilo', 'kilos', 'kilogramme', 'kilogrammes'}


# ----------------------------------------------------------------------------------------------------------------
# Petits outils
# ----------------------------------------------------------------------------------------------------------------
def money(value):
    """Montant en FCFA (float arrondi), ``None`` conservé."""
    if value is None:
        return None
    return round(float(value), 2)


def ratio(numerator, denominator, digits=2):
    """Division sûre : ``None`` si une valeur manque ou si le dénominateur est nul."""
    if numerator is None or denominator is None:
        return None
    denominator = float(denominator)
    if denominator == 0:
        return None
    return round(float(numerator) / denominator, digits)


def change(current, previous):
    """Évolution relative en % par rapport à la période précédente (``None`` si la base est nulle)."""
    if current is None or previous is None or float(previous) == 0:
        return None
    return round((float(current) - float(previous)) / abs(float(previous)) * 100, 1)


def normalise_quantity(quantity, unit):
    """Ramène les tonnes en kg ; les autres unités (sacs, têtes…) restent séparées."""
    unit_key = (unit or '').strip().lower()
    if unit_key in _TONNE_UNITS:
        return float(quantity) * 1000, 'kg'
    if unit_key in _KG_UNITS:
        return float(quantity), 'kg'
    return float(quantity), (unit or '').strip() or 'unité'


def previous_period(start, end):
    length = (end - start).days + 1
    prev_end = start - datetime.timedelta(days=1)
    return prev_end - datetime.timedelta(days=length - 1), prev_end


def month_starts(start, end):
    current = start.replace(day=1)
    while current <= end:
        yield current
        current = (current.replace(day=28) + datetime.timedelta(days=4)).replace(day=1)


# ----------------------------------------------------------------------------------------------------------------
# Lectures filtrées par propriétaire
# ----------------------------------------------------------------------------------------------------------------
# ``crops`` : liste d'identifiants de cultures quand l'écran est filtré (parcelle ou culture), sinon ``None``.
# Les additions sont faites par la base de données : une grande exploitation compte des milliers d'opérations.
SALE_AMOUNT = ExpressionWrapper(F('quantity_sold') * F('price_per_unit'), output_field=FloatField())


def _sales(user, start, end, crops=None):
    qs = Sale.objects.filter(Q(user=user) | Q(crop__user=user), date__gte=start, date__lte=end)
    return qs if crops is None else qs.filter(crop_id__in=crops)


def _transactions(user, start, end, crops=None):
    qs = Transaction.objects.filter(user=user, date__gte=start, date__lte=end)
    return qs if crops is None else qs.filter(crop_id__in=crops)


def _decimal(value):
    return Decimal(str(round(value or 0, 2)))


def _grouped(queryset, *fields, total):
    """``GROUP BY`` sur ``fields`` (l'ordre par défaut du modèle est retiré, sinon il fausserait les groupes)."""
    return queryset.order_by().values(*fields).annotate(total=Sum(total))


def finance_totals(user, start, end, crops=None):
    sales = _sales(user, start, end, crops).aggregate(total=Sum(SALE_AMOUNT), count=Count('id'))
    txs = _transactions(user, start, end, crops).aggregate(
        other_income=Sum('amount', filter=Q(transaction_type='income', sale__isnull=True)),
        expenses=Sum('amount', filter=Q(transaction_type='expense')))
    sales_total = _decimal(sales['total'])
    other_income = _decimal(txs['other_income'])
    expenses = _decimal(txs['expenses'])
    revenue = sales_total + other_income
    net = revenue - expenses
    return {
        'revenue': money(revenue),
        'sales_revenue': money(sales_total),
        'other_income': money(other_income),
        'expenses': money(expenses),
        'net_profit': money(net),
        # Marge nette en % du chiffre d'affaires : non calculable sans chiffre d'affaires
        'net_margin_pct': ratio(net * 100, revenue, 1),
        'sales_count': sales['count'],
    }


def monthly_series(user, start, end, crops=None):
    buckets = {m: {'revenue': Decimal('0'), 'expenses': Decimal('0')} for m in month_starts(start, end)}

    def add(date, key, value):
        bucket = buckets.get(date.replace(day=1))
        if bucket is not None:
            bucket[key] += _decimal(value)

    for row in _grouped(_sales(user, start, end, crops), 'date', total=SALE_AMOUNT):
        add(row['date'], 'revenue', row['total'])
    txs = _transactions(user, start, end, crops)
    for row in _grouped(txs.filter(transaction_type='expense'), 'date', total='amount'):
        add(row['date'], 'expenses', row['total'])
    for row in _grouped(txs.filter(transaction_type='income', sale__isnull=True), 'date', total='amount'):
        add(row['date'], 'revenue', row['total'])
    return [{
        'month': m.isoformat()[:7],
        'label': f"{MONTHS_FR[m.month - 1]} {m.year}",
        'revenue': money(v['revenue']),
        'expenses': money(v['expenses']),
        'net_profit': money(v['revenue'] - v['expenses']),
    } for m, v in buckets.items()]


def expenses_by_category(user, start, end, crops=None):
    totals = defaultdict(Decimal)
    expenses = _transactions(user, start, end, crops).filter(transaction_type='expense')
    for row in _grouped(expenses, 'category', total='amount'):
        totals[row['category'] or 'autre'] += _decimal(row['total'])
    grand = sum(totals.values(), Decimal('0'))
    rows = [{
        'category': code,
        'label': CATEGORY_LABELS.get(code, code),
        'amount': money(amount),
        'share_pct': ratio(amount * 100, grand, 1),
    } for code, amount in totals.items()]
    return sorted(rows, key=lambda r: r['amount'], reverse=True)


# ----------------------------------------------------------------------------------------------------------------
# Cultures et parcelles
# ----------------------------------------------------------------------------------------------------------------
def _crop_figures(user, start, end):
    """Revenus, coûts et récoltes par culture sur la période (clé : id de culture)."""
    figures = defaultdict(lambda: {'revenue': Decimal('0'), 'costs': Decimal('0'), 'harvest': defaultdict(float)})
    for row in _grouped(_sales(user, start, end).filter(crop__isnull=False), 'crop_id', total=SALE_AMOUNT):
        figures[row['crop_id']]['revenue'] += _decimal(row['total'])
    expenses = _transactions(user, start, end).filter(transaction_type='expense', crop__isnull=False)
    for row in _grouped(expenses, 'crop_id', total='amount'):
        figures[row['crop_id']]['costs'] += _decimal(row['total'])
    harvests = Harvest.objects.filter(user=user, crop__user=user, date__gte=start, date__lte=end)
    for row in _grouped(harvests, 'crop_id', 'unit', total='quantity'):
        qty, unit = normalise_quantity(row['total'], row['unit'])
        figures[row['crop_id']]['harvest'][unit] += qty
    return figures


def _profitability(revenue, costs, area, harvest):
    profit = revenue - costs
    return {
        'revenue': money(revenue),
        'costs': money(costs),
        'profit': money(profit),
        'revenue_per_ha': ratio(revenue, area),
        'cost_per_ha': ratio(costs, area),
        'profit_per_ha': ratio(profit, area),
        'harvest': [{'unit': u, 'quantity': round(q, 2), 'yield_per_ha': ratio(q, area)} for u, q in harvest.items()],
    }


_NO_PROFITABILITY = {'revenue': None, 'costs': None, 'profit': None, 'revenue_per_ha': None, 'cost_per_ha': None,
                     'profit_per_ha': None, 'harvest': []}


def crops_overview(user, start, end, today, crops=None, figures=None):
    figures = _crop_figures(user, start, end) if figures is None else figures
    queryset = Crop.objects.filter(user=user)
    if crops is not None:
        queryset = queryset.filter(id__in=crops)
    else:
        # Les cultures de la période : en terre pendant celle-ci, ou avec des ventes, dépenses ou récoltes dedans
        queryset = queryset.filter(Q(planting_date__lte=end, expected_harvest_date__gte=start) | Q(id__in=list(figures)))
    rows = []
    for crop in queryset.order_by('expected_harvest_date'):
        f = figures.get(crop.id) or {'revenue': Decimal('0'), 'costs': Decimal('0'), 'harvest': {}}
        cycle = (crop.expected_harvest_date - crop.planting_date).days
        elapsed = (today - crop.planting_date).days
        progress = None if cycle <= 0 else max(0, min(100, round(elapsed / cycle * 100)))
        rows.append({
            'id': str(crop.id),
            'name': crop.name,
            'crop_type': crop.crop_type,
            'status': crop.status,
            'area_ha': crop.area_size,
            'location': crop.location,
            'planting_date': crop.planting_date.isoformat(),
            'expected_harvest_date': crop.expected_harvest_date.isoformat(),
            'progress_pct': 100 if crop.status == 'harvested' else progress,
            'days_to_harvest': (crop.expected_harvest_date - today).days,
            **_profitability(f['revenue'], f['costs'], crop.area_size, f['harvest']),
        })
    return rows


def plots_overview(farm, start, end, only_plot=None, only_crops=None, figures=None):
    figures = _crop_figures(farm.owner, start, end) if figures is None else figures
    rows = []
    for plot in farm.plots.prefetch_related('crops', 'employees').all():
        revenue, costs, harvest = Decimal('0'), Decimal('0'), defaultdict(float)
        crops = [c for c in plot.crops.all() if c.user_id == farm.owner_id]
        if only_plot is not None and plot.id != only_plot.id:
            continue
        if only_crops is not None:
            crops = [c for c in crops if c.id in only_crops]
            if not crops and only_plot is None:
                continue
        for crop in crops:
            f = figures.get(crop.id)
            if not f:
                continue
            revenue += f['revenue']
            costs += f['costs']
            for unit, qty in f['harvest'].items():
                harvest[unit] += qty
        rows.append({
            'id': str(plot.id),
            'name': plot.name,
            'area_ha': float(plot.area_ha),
            'latitude': float(plot.latitude) if plot.latitude is not None else None,
            'longitude': float(plot.longitude) if plot.longitude is not None else None,
            'soil_type': plot.get_soil_type_display(),
            'irrigation': plot.get_irrigation_display(),
            # Cultures de la période seulement (la rentabilité, elle, suit les ventes et dépenses datées)
            'crops': [{'id': str(c.id), 'name': c.name, 'status': c.status} for c in crops
                      if (c.planting_date <= end and c.expected_harvest_date >= start) or c.id in figures],
            'employees_count': sum(1 for e in plot.employees.all() if e.is_active),
            # Sans culture rattachée, la rentabilité de la parcelle n'est pas calculable (et non nulle)
            **(_profitability(revenue, costs, plot.area_ha, harvest) if crops else _NO_PROFITABILITY),
        })
    return rows


def total_area(farm):
    """Surface suivie : somme des parcelles, sinon surface déclarée, sinon non calculable."""
    areas = [p.area_ha for p in farm.plots.all()]
    if areas:
        return sum(areas, Decimal('0'))
    return farm.total_area_ha


# ----------------------------------------------------------------------------------------------------------------
# Employés, matériel, stock
# ----------------------------------------------------------------------------------------------------------------
def workforce(farm, start, end, area, plot=None):
    employees = Employee.objects.filter(farm=farm)
    payments = PayrollPayment.objects.filter(farm=farm, date__gte=start, date__lte=end)
    if plot is not None:
        employees = employees.filter(plot=plot)
        payments = payments.filter(employee__plot=plot)
    active = list(employees.filter(is_active=True))
    costs = [e.monthly_cost for e in active]
    known = [c for c in costs if c is not None]
    by_contract = defaultdict(int)
    for e in active:
        by_contract[e.get_contract_type_display()] += 1
    paid = _decimal(payments.aggregate(total=Sum('amount'))['total'])
    return {
        'headcount': len(active),
        'inactive_count': employees.filter(is_active=False).count(),
        'by_contract': [{'label': k, 'count': v} for k, v in sorted(by_contract.items())],
        # Masse salariale mensuelle prévue : non calculable si aucun coût n'est connu
        'monthly_payroll': money(sum(known, Decimal('0'))) if known else None,
        'monthly_payroll_unknown_count': len(costs) - len(known),
        'paid_in_period': money(paid),
        'labour_cost_per_ha': ratio(paid, area),
    }


def equipment_overview(farm, start, end, today):
    items = list(Equipment.objects.filter(farm=farm))
    values = [e.purchase_price for e in items if e.purchase_price is not None]
    by_condition = defaultdict(int)
    for e in items:
        by_condition[e.get_condition_display()] += 1
    maintenance = sum((m.cost for m in MaintenanceRecord.objects.filter(
        farm=farm, date__gte=start, date__lte=end)), Decimal('0'))
    horizon = today + datetime.timedelta(days=UPCOMING_DAYS)

    def row(e):
        return {'id': str(e.id), 'name': e.name, 'type': e.get_equipment_type_display(),
                'next_maintenance_date': e.next_maintenance_date.isoformat(),
                'days': (e.next_maintenance_date - today).days}

    dated = [e for e in items if e.next_maintenance_date]
    return {
        'count': len(items),
        'by_condition': [{'label': k, 'count': v} for k, v in sorted(by_condition.items())],
        'purchase_value': money(sum(values, Decimal('0'))) if values else None,
        'purchase_value_unknown_count': len(items) - len(values),
        'maintenance_cost_in_period': money(maintenance),
        'maintenance_overdue': [row(e) for e in sorted(dated, key=lambda e: e.next_maintenance_date)
                                if e.next_maintenance_date < today],
        'maintenance_upcoming': [row(e) for e in sorted(dated, key=lambda e: e.next_maintenance_date)
                                 if today <= e.next_maintenance_date <= horizon],
        'out_of_order_count': sum(1 for e in items if e.condition in ('panne', 'hors_service')),
    }


def stock_overview(user):
    from .stock import stock_rows  # import tardif : ``stock`` dépend des vues, qui dépendent de ce module

    items = stock_rows(user)
    return {
        'items_count': len(items),
        'items': items,
        'alerts': [{k: i[k] for k in ('id', 'name', 'quantity', 'unit')} for i in items if i['alert']],
    }


def upcoming_harvests(user, today, only_crops=None):
    horizon = today + datetime.timedelta(days=UPCOMING_DAYS)
    crops = (Crop.objects.filter(user=user, expected_harvest_date__gte=today, expected_harvest_date__lte=horizon)
             .exclude(status='harvested').order_by('expected_harvest_date'))
    if only_crops is not None:
        crops = crops.filter(id__in=only_crops)
    return [{'id': str(c.id), 'name': c.name, 'area_ha': c.area_size,
             'expected_harvest_date': c.expected_harvest_date.isoformat(),
             'days': (c.expected_harvest_date - today).days} for c in crops]


# ----------------------------------------------------------------------------------------------------------------
# Vue d'ensemble
# ----------------------------------------------------------------------------------------------------------------
def build_alerts(finance, equipment, stock, harvests, workforce_data):
    alerts = []
    for e in equipment['maintenance_overdue']:
        alerts.append({'level': 'danger', 'kind': 'maintenance',
                       'message': f"Entretien en retard : {e['name']} (prévu le {e['next_maintenance_date']})"})
    if equipment['out_of_order_count']:
        alerts.append({'level': 'warning', 'kind': 'equipment',
                       'message': f"{equipment['out_of_order_count']} matériel(s) en panne ou hors service"})
    for s in stock['alerts']:
        alerts.append({'level': 'warning', 'kind': 'stock', 'message': f"Stock en alerte : {s['name']} ({s['quantity']} {s['unit']})"})
    for h in harvests:
        alerts.append({'level': 'info', 'kind': 'harvest',
                       'message': f"Récolte prévue dans {h['days']} jour(s) : {h['name']}"})
    for e in equipment['maintenance_upcoming']:
        alerts.append({'level': 'info', 'kind': 'maintenance',
                       'message': f"Entretien à prévoir dans {e['days']} jour(s) : {e['name']}"})
    if finance['net_profit'] is not None and finance['net_profit'] < 0:
        alerts.append({'level': 'danger', 'kind': 'finance',
                       'message': "Les dépenses dépassent les revenus sur la période."})
    if workforce_data['monthly_payroll_unknown_count']:
        alerts.append({'level': 'info', 'kind': 'workforce',
                       'message': (f"{workforce_data['monthly_payroll_unknown_count']} employé(s) payé(s) à la journée "
                                   "sans nombre de jours par mois : leur coût mensuel n'est pas calculable.")})
    return alerts


def task_alerts(farm, today):
    late = farm.tasks.exclude(status='done').filter(due_date__lt=today)
    count = late.count()
    if not count:
        return []
    names = ', '.join(t.title for t in late[:3])
    return [{'level': 'warning', 'kind': 'task', 'message': f"{count} tâche(s) en retard : {names}"}]


def scope_crop_ids(plot=None, crop=None):
    """Cultures concernées par le filtre : ``None`` sans filtre, liste (éventuellement vide) sinon."""
    if plot is None and crop is None:
        return None
    if plot is None:
        return [crop.id]
    ids = [c.id for c in plot.crops.all()]
    if crop is None:
        return ids
    return [crop.id] if crop.id in ids else []


def overview(farm, start, end, today=None, plot=None, crop=None):
    today = today or datetime.date.today()
    user = farm.owner
    crops = scope_crop_ids(plot, crop)
    prev_start, prev_end = previous_period(start, end)
    current = finance_totals(user, start, end, crops)
    previous = finance_totals(user, prev_start, prev_end, crops)
    if crop is not None:
        area = Decimal(str(crop.area_size))
    elif plot is not None:
        area = plot.area_ha
    else:
        area = total_area(farm)
    # Les salariés sont rattachés à une parcelle, pas à une culture
    workforce_plot = plot or (crop.enterprise_plots.filter(farm=farm).first() if crop is not None else None)
    workforce_data = workforce(farm, start, end, area, workforce_plot)
    equipment = equipment_overview(farm, start, end, today)
    stock = stock_overview(user)
    harvests = upcoming_harvests(user, today, crops)
    figures = _crop_figures(user, start, end)
    plots = plots_overview(farm, start, end, plot, crops, figures)
    return {
        'farm': {'id': str(farm.id), 'name': farm.name, 'region': farm.region, 'is_demo': farm.is_demo},
        'period': {'start': start.isoformat(), 'end': end.isoformat(),
                   'previous_start': prev_start.isoformat(), 'previous_end': prev_end.isoformat()},
        'area_ha': money(area),
        'plots_count': len(plots) if crops is not None else farm.plots.count(),
        'filter': {
            'plot': {'id': str(plot.id), 'name': plot.name} if plot is not None else None,
            'crop': {'id': str(crop.id), 'name': crop.name} if crop is not None else None,
            'crop_ids': [str(c) for c in crops] if crops is not None else None,
        },
        'finance': {
            'current': current,
            'previous': previous,
            'change_pct': {k: change(current[k], previous[k]) for k in ('revenue', 'expenses', 'net_profit')},
            'profit_per_ha': ratio(current['net_profit'], area),
        },
        'monthly': monthly_series(user, start, end, crops),
        'expenses_by_category': expenses_by_category(user, start, end, crops),
        'plots': plots,
        'crops': crops_overview(user, start, end, today, crops, figures),
        'workforce': workforce_data,
        'equipment': equipment,
        'stock': stock,
        'upcoming_harvests': harvests,
        'alerts': task_alerts(farm, today) + build_alerts(current, equipment, stock, harvests, workforce_data),
        'generated_at': datetime.datetime.now().isoformat(timespec='seconds'),
    }
