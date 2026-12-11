"""
Actions d'ÉCRITURE que l'assistant peut proposer.

Chaque action a deux temps :
- ``prepare`` : vérifie les valeurs écrites par le modèle (avec les mêmes sérialiseurs que les formulaires du site) et
  produit le résumé montré à l'utilisateur. Rien n'est modifié ;
- ``execute`` : appelée seulement quand l'utilisateur confirme ; tout est revérifié avant d'écrire.

Aucune suppression n'est proposée.
"""
import datetime
from dataclasses import dataclass
from types import SimpleNamespace

from django.db import transaction

from apps.agriculture.models import Crop
from apps.finances.categories import CATEGORY_CHOICES, category_label, infer_expense_category
from apps.finances.serializers import SaleSerializer, TransactionSerializer
from apps.finances.services import apply_sale
from apps.inventory.models import StockItem
from apps.inventory.services import change_stock, create_stock_item

from ..models import Employee, Equipment, Plot, Supplier, Task
from ..serializers import (EmployeeSerializer, EquipmentSerializer, MaintenanceRecordSerializer,
                           PayrollPaymentSerializer, PlotSerializer)
from ..extras import InvoiceSerializer
from ..stock import PurchaseSerializer
from ..tasks import TaskSerializer
from . import common
from .common import ArgError
from .rag import plain

MONTHS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre',
          'novembre', 'décembre']


@dataclass
class Prepared:
    kind: str
    params: dict
    title: str
    details: list


ACTIONS = {}  # nom -> (prepare, execute, description donnée au modèle)


def action(name, description):
    def register(cls):
        ACTIONS[name] = (cls.prepare, cls.execute, description)
        return cls
    return register


# ----------------------------------------------------------------------------------------------------------------
# Outils communs
# ----------------------------------------------------------------------------------------------------------------
def fcfa(value):
    return f"{int(round(float(value))):,}".replace(',', ' ') + ' FCFA'


def french_date(value):
    d = datetime.date.fromisoformat(str(value))
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def _rows(*pairs):
    return [{'label': label, 'value': str(value)} for label, value in pairs if value not in (None, '')]


def _flatten(errors):
    parts = []
    for name, messages in errors.items():
        messages = messages if isinstance(messages, (list, tuple)) else [messages]
        prefix = '' if name in ('non_field_errors', 'detail') else f"{name} : "
        parts.append(prefix + ' '.join(str(m) for m in messages))
    return ' ; '.join(parts)


def _valid(serializer):
    if not serializer.is_valid():
        raise ArgError(_flatten(serializer.errors))
    return serializer


def _farm_context(farm):
    return {'farm': farm}


def _owner_context(farm):
    return {'request': SimpleNamespace(user=farm.owner)}


def _employee(farm, args):
    return common.find_one(Employee.objects.filter(farm=farm), 'full_name', common.text(args, 'employe', "le nom de l'employé"), 'Employé')


def _equipment(farm, args):
    return common.find_one(Equipment.objects.filter(farm=farm), 'name', common.text(args, 'materiel', 'le matériel'), 'Matériel')


def _plot(farm, name):
    return common.find_one(Plot.objects.filter(farm=farm), 'name', name, 'Parcelle') if name else None


def _crop(farm, name):
    return common.find_one(Crop.objects.filter(user=farm.owner), 'name', name, 'Culture') if name else None


def _saved(model, farm, pk, label):
    obj = model.objects.filter(farm=farm, pk=pk).first()
    if obj is None:
        raise ArgError(f"{label} n'existe plus.")
    return obj


def _basis(args, default='monthly'):
    value = plain(args.get('base') or '')
    if not value:
        return default
    return 'daily' if ('jour' in value or value == 'daily') else 'monthly'


# ----------------------------------------------------------------------------------------------------------------
# Personnel
# ----------------------------------------------------------------------------------------------------------------
@action('ajouter_employe', "args: nom*, poste*, salaire*, base (mois|jour), contrat (cdi|cdd|saisonnier|journalier|stagiaire), telephone, date_embauche, parcelle, jours_par_mois")
class AddEmployee:
    @staticmethod
    def prepare(farm, args, today):
        basis = _basis(args)
        plot = _plot(farm, args.get('parcelle'))
        hired = common.date(args, 'date_embauche', today, "La date d'embauche")
        days = common.number(args, 'jours_par_mois', 'Jours par mois', required=False)
        data = {
            'full_name': common.text(args, 'nom', "le nom de l'employé", 160),
            'position': common.text(args, 'poste', 'le poste', 120),
            'pay_rate': str(common.number(args, 'salaire', 'Le salaire')),
            'pay_basis': basis,
            'contract_type': common.choice(args, 'contrat', Employee.CONTRACT_CHOICES,
                                           'journalier' if basis == 'daily' else 'cdi', 'Contrat'),
            'phone': common.text(args, 'telephone', max_length=20),
            'hire_date': hired.isoformat(),
            'days_per_month': int(days) if days else None,
            'plot': str(plot.id) if plot else None,
        }
        _valid(EmployeeSerializer(data=data, context=_farm_context(farm)))
        homonym = Employee.objects.filter(farm=farm, full_name__iexact=data['full_name']).exists()
        details = _rows(
            ('Nom', data['full_name']), ('Poste', data['position']),
            ('Contrat', dict(Employee.CONTRACT_CHOICES)[data['contract_type']]),
            ('Salaire', f"{fcfa(data['pay_rate'])} {'par jour' if basis == 'daily' else 'par mois'}"),
            ('Embauche', french_date(data['hire_date'])), ('Téléphone', data['phone']),
            ('Parcelle', plot.name if plot else None),
            ('Attention', 'Un employé porte déjà ce nom' if homonym else None))
        return data, f"Ajouter l'employé {data['full_name']}", details

    @staticmethod
    def execute(farm, params):
        _valid(EmployeeSerializer(data=params, context=_farm_context(farm))).save(farm=farm)
        return f"{params['full_name']} a rejoint la liste du personnel."


@action('modifier_employe', "args: employe*, puis au moins un de: salaire, base, poste, telephone, parcelle, actif (true|false)")
class EditEmployee:
    @staticmethod
    def prepare(farm, args, today):
        employee = _employee(farm, args)
        changes, details = {}, [('Employé', f"{employee.full_name} ({employee.position})")]
        if args.get('salaire'):
            changes['pay_rate'] = str(common.number(args, 'salaire', 'Le salaire'))
            details.append(('Salaire', f"{fcfa(employee.pay_rate)} → {fcfa(changes['pay_rate'])}"))
        if args.get('base'):
            changes['pay_basis'] = _basis(args)
            details.append(('Base', 'par jour' if changes['pay_basis'] == 'daily' else 'par mois'))
        if args.get('poste'):
            changes['position'] = common.text(args, 'poste', max_length=120)
            details.append(('Poste', f"{employee.position} → {changes['position']}"))
        if args.get('telephone'):
            changes['phone'] = common.text(args, 'telephone', max_length=20)
            details.append(('Téléphone', changes['phone']))
        if args.get('parcelle'):
            plot = _plot(farm, args['parcelle'])
            changes['plot'] = str(plot.id)
            details.append(('Parcelle', plot.name))
        if args.get('actif') is not None and args.get('actif') != '':
            active = args['actif'] not in (False, 'false', 'non')
            changes['is_active'] = active
            details.append(('Statut', 'Actif' if active else 'Ne travaille plus ici'))
        if not changes:
            raise ArgError("Il manque : ce qu'il faut modifier.")
        _valid(EmployeeSerializer(employee, data=changes, partial=True, context=_farm_context(farm)))
        return {'id': str(employee.id), 'changes': changes}, f"Modifier la fiche de {employee.full_name}", _rows(*details)

    @staticmethod
    def execute(farm, params):
        employee = _saved(Employee, farm, params['id'], 'Cet employé')
        _valid(EmployeeSerializer(employee, data=params['changes'], partial=True, context=_farm_context(farm))).save()
        return f"La fiche de {employee.full_name} est à jour."


@action('payer_salaire', "enregistre un salaire versé. args: employe*, montant (défaut: salaire mensuel), date, periode (ex: décembre 2026)")
class PaySalary:
    @staticmethod
    def prepare(farm, args, today):
        employee = _employee(farm, args)
        amount = common.number(args, 'montant', 'Le montant', required=False) or employee.monthly_cost
        if not amount:
            raise ArgError(f"Il manque : le montant versé à {employee.full_name} (payé à la journée).")
        date = common.date(args, 'date', today)
        period = common.text(args, 'periode', max_length=60) or f"{MONTHS[date.month - 1]} {date.year}"
        data = {'employee': str(employee.id), 'amount': str(amount), 'date': date.isoformat(), 'period_label': period}
        _valid(PayrollPaymentSerializer(data=data, context=_farm_context(farm)))
        already = employee.payments.filter(period_label__iexact=period).exists()
        details = _rows(('Employé', employee.full_name), ('Montant', fcfa(amount)), ('Date', french_date(date)),
                        ('Période', period),
                        ('Attention', 'Un versement existe déjà pour cette période' if already else None))
        return data, f"Enregistrer le salaire de {employee.full_name}", details

    @staticmethod
    def execute(farm, params):
        payment = _valid(PayrollPaymentSerializer(data=params, context=_farm_context(farm))).save(farm=farm)
        return f"Salaire de {fcfa(payment.amount)} enregistré et ajouté aux dépenses."


# ----------------------------------------------------------------------------------------------------------------
# Argent
# ----------------------------------------------------------------------------------------------------------------
def _save_transaction(farm, params):
    return _valid(TransactionSerializer(data=params, context=_owner_context(farm))).save(user=farm.owner)


@action('enregistrer_depense', "args: montant*, description*, categorie (" + '|'.join(c for c, _ in CATEGORY_CHOICES) + "), date, culture")
class AddExpense:
    @staticmethod
    def prepare(farm, args, today):
        description = common.text(args, 'description', 'ce qui a été acheté', 255)
        crop = _crop(farm, args.get('culture'))
        category = common.choice(args, 'categorie', CATEGORY_CHOICES, label='Catégorie') or infer_expense_category(description)
        data = {'transaction_type': 'expense', 'amount': str(common.number(args, 'montant', 'Le montant')),
                'description': description, 'category': category, 'date': common.date(args, 'date', today).isoformat(),
                'crop': str(crop.id) if crop else None}
        _valid(TransactionSerializer(data=data, context=_owner_context(farm)))
        details = _rows(('Montant', fcfa(data['amount'])), ('Libellé', description), ('Catégorie', category_label(category)),
                        ('Date', french_date(data['date'])), ('Culture', crop.name if crop else None))
        return data, f"Enregistrer une dépense de {fcfa(data['amount'])}", details

    @staticmethod
    def execute(farm, params):
        tx = _save_transaction(farm, params)
        return f"Dépense de {fcfa(tx.amount)} enregistrée."


@action('enregistrer_revenu', "revenu qui n'est PAS une vente de récolte (subvention, location…). args: montant*, description*, date")
class AddIncome:
    @staticmethod
    def prepare(farm, args, today):
        data = {'transaction_type': 'income', 'amount': str(common.number(args, 'montant', 'Le montant')),
                'description': common.text(args, 'description', "l'origine du revenu", 255),
                'date': common.date(args, 'date', today).isoformat()}
        _valid(TransactionSerializer(data=data, context=_owner_context(farm)))
        details = _rows(('Montant', fcfa(data['amount'])), ('Libellé', data['description']), ('Date', french_date(data['date'])))
        return data, f"Enregistrer un revenu de {fcfa(data['amount'])}", details

    @staticmethod
    def execute(farm, params):
        tx = _save_transaction(farm, params)
        return f"Revenu de {fcfa(tx.amount)} enregistré."


@action('enregistrer_vente', "args: produit*, quantite*, prix_unitaire*, date, acheteur, culture")
class AddSale:
    @staticmethod
    def prepare(farm, args, today):
        crop = _crop(farm, args.get('culture'))
        data = {'product_name': common.text(args, 'produit', 'le produit vendu', 255),
                'quantity_sold': float(common.number(args, 'quantite', 'La quantité')),
                'price_per_unit': str(common.number(args, 'prix_unitaire', 'Le prix unitaire')),
                'date': common.date(args, 'date', today).isoformat(),
                'buyer': common.text(args, 'acheteur', max_length=255)}
        if crop:
            data['crop'] = str(crop.id)
        _valid(SaleSerializer(data=data, context=_owner_context(farm)))
        total = data['quantity_sold'] * float(data['price_per_unit'])
        details = _rows(('Produit', data['product_name']), ('Quantité', f"{data['quantity_sold']:g}"),
                        ('Prix unitaire', fcfa(data['price_per_unit'])), ('Total', fcfa(total)),
                        ('Date', french_date(data['date'])), ('Client', data['buyer']))
        return data, f"Enregistrer une vente de {fcfa(total)}", details

    @staticmethod
    def execute(farm, params):
        with transaction.atomic():
            sale = _valid(SaleSerializer(data=params, context=_owner_context(farm))).save(user=farm.owner)
            apply_sale(sale, farm.owner)
        return f"Vente de {fcfa(sale.total_revenue)} enregistrée."


# ----------------------------------------------------------------------------------------------------------------
# Matériel
# ----------------------------------------------------------------------------------------------------------------
@action('ajouter_materiel', "args: nom*, type* (" + '|'.join(c for c, _ in Equipment.TYPE_CHOICES) + "), etat, prix_achat, date_achat, prochain_entretien")
class AddEquipment:
    @staticmethod
    def prepare(farm, args, today):
        price = common.number(args, 'prix_achat', "Le prix d'achat", required=False)
        bought = common.date(args, 'date_achat', None, "La date d'achat")
        upcoming = common.date(args, 'prochain_entretien', None, 'La date du prochain entretien')
        data = {'name': common.text(args, 'nom', 'le nom du matériel', 160),
                'equipment_type': common.choice(args, 'type', Equipment.TYPE_CHOICES, 'autre', 'Type'),
                'condition': common.choice(args, 'etat', Equipment.CONDITION_CHOICES, 'bon', 'État'),
                'purchase_price': str(price) if price else None,
                'purchase_date': bought.isoformat() if bought else None,
                'next_maintenance_date': upcoming.isoformat() if upcoming else None}
        _valid(EquipmentSerializer(data=data, context=_farm_context(farm)))
        details = _rows(('Nom', data['name']), ('Type', dict(Equipment.TYPE_CHOICES)[data['equipment_type']]),
                        ('État', dict(Equipment.CONDITION_CHOICES)[data['condition']]),
                        ("Prix d'achat", fcfa(price) if price else None),
                        ('Prochain entretien', french_date(upcoming) if upcoming else None))
        return data, f"Ajouter le matériel « {data['name']} »", details

    @staticmethod
    def execute(farm, params):
        _valid(EquipmentSerializer(data=params, context=_farm_context(farm))).save(farm=farm)
        return f"« {params['name']} » a été ajouté au matériel."


@action('planifier_entretien', "programme la date d'un entretien à venir (vidange, révision). args: materiel*, date*, note")
class PlanMaintenance:
    @staticmethod
    def prepare(farm, args, today):
        equipment = _equipment(farm, args)
        date = common.date(args, 'date', None)
        if not date:
            raise ArgError("Il manque : la date de l'entretien.")
        if date < today:
            raise ArgError("La date d'un entretien à prévoir ne peut pas être passée.")
        note = common.text(args, 'note', max_length=200)
        details = _rows(('Matériel', equipment.name), ('Date prévue', french_date(date)), ('Travail', note),
                        ('Remplace', french_date(equipment.next_maintenance_date) if equipment.next_maintenance_date else None))
        return ({'id': str(equipment.id), 'date': date.isoformat(), 'note': note},
                f"Planifier un entretien : {equipment.name}", details)

    @staticmethod
    def execute(farm, params):
        equipment = _saved(Equipment, farm, params['id'], 'Ce matériel')
        equipment.next_maintenance_date = datetime.date.fromisoformat(params['date'])
        if params.get('note'):
            line = f"Prévu le {french_date(params['date'])} : {params['note']}"
            equipment.notes = f"{equipment.notes}\n{line}".strip()
        equipment.save(update_fields=['next_maintenance_date', 'notes'])
        return f"Entretien de « {equipment.name} » prévu le {french_date(params['date'])}."


@action('enregistrer_entretien', "entretien déjà fait et payé. args: materiel*, description*, cout*, date, prochain_entretien")
class AddMaintenance:
    @staticmethod
    def prepare(farm, args, today):
        equipment = _equipment(farm, args)
        data = {'equipment': str(equipment.id), 'description': common.text(args, 'description', 'le travail fait', 255),
                'cost': str(common.number(args, 'cout', 'Le coût')), 'date': common.date(args, 'date', today).isoformat()}
        _valid(MaintenanceRecordSerializer(data=data, context=_farm_context(farm)))
        upcoming = common.date(args, 'prochain_entretien', None, 'La date du prochain entretien')
        details = _rows(('Matériel', equipment.name), ('Travail', data['description']), ('Coût', fcfa(data['cost'])),
                        ('Date', french_date(data['date'])),
                        ('Prochain entretien', french_date(upcoming) if upcoming else None))
        return ({**data, 'next': upcoming.isoformat() if upcoming else None},
                f"Enregistrer un entretien : {equipment.name}", details)

    @staticmethod
    def execute(farm, params):
        data = {k: v for k, v in params.items() if k != 'next'}
        with transaction.atomic():
            record = _valid(MaintenanceRecordSerializer(data=data, context=_farm_context(farm))).save(farm=farm)
            if params.get('next'):
                Equipment.objects.filter(farm=farm, pk=record.equipment_id).update(next_maintenance_date=params['next'])
        return f"Entretien enregistré ({fcfa(record.cost)}) et ajouté aux dépenses."


@action('changer_etat_materiel', "args: materiel*, etat* (bon|moyen|panne|hors_service)")
class SetEquipmentCondition:
    @staticmethod
    def prepare(farm, args, today):
        equipment = _equipment(farm, args)
        condition = common.choice(args, 'etat', Equipment.CONDITION_CHOICES, label='État')
        if not condition:
            raise ArgError("Il manque : le nouvel état.")
        labels = dict(Equipment.CONDITION_CHOICES)
        details = _rows(('Matériel', equipment.name), ('État', f"{labels[equipment.condition]} → {labels[condition]}"))
        return {'id': str(equipment.id), 'condition': condition}, f"Changer l'état : {equipment.name}", details

    @staticmethod
    def execute(farm, params):
        equipment = _saved(Equipment, farm, params['id'], 'Ce matériel')
        equipment.condition = params['condition']
        equipment.save(update_fields=['condition'])
        return f"« {equipment.name} » est noté : {equipment.get_condition_display().lower()}."


# ----------------------------------------------------------------------------------------------------------------
# Parcelles et stock
# ----------------------------------------------------------------------------------------------------------------
@action('ajouter_parcelle', "args: nom*, surface_ha*, sol (dior|deck|deck_dior|argilo_limoneux|lateritique|sale|autre), irrigation (pluvial|goutte_a_goutte|aspersion|gravitaire|manuel)")
class AddPlot:
    @staticmethod
    def prepare(farm, args, today):
        data = {'name': common.text(args, 'nom', 'le nom de la parcelle', 120),
                'area_ha': str(common.number(args, 'surface_ha', 'La surface')),
                'soil_type': common.choice(args, 'sol', Plot.SOIL_CHOICES, 'inconnu', 'Sol'),
                'irrigation': common.choice(args, 'irrigation', Plot.IRRIGATION_CHOICES, 'pluvial', 'Irrigation')}
        _valid(PlotSerializer(data=data, context=_farm_context(farm)))
        details = _rows(('Nom', data['name']), ('Surface', f"{float(data['area_ha']):g} ha"),
                        ('Sol', dict(Plot.SOIL_CHOICES)[data['soil_type']]),
                        ('Irrigation', dict(Plot.IRRIGATION_CHOICES)[data['irrigation']]))
        return data, f"Ajouter la parcelle « {data['name']} »", details

    @staticmethod
    def execute(farm, params):
        _valid(PlotSerializer(data=params, context=_farm_context(farm))).save(farm=farm)
        return f"La parcelle « {params['name']} » a été créée."


@action('mouvement_stock', "entrée ou sortie de stock. args: article*, sens* (entree|sortie), quantite*, unite (si nouvel article)")
class MoveStock:
    @staticmethod
    def prepare(farm, args, today):
        name = common.text(args, 'article', "l'article", 255)
        incoming = not plain(args.get('sens') or 'entree').startswith(('sort', 'out', 'ret'))
        quantity = float(common.number(args, 'quantite', 'La quantité'))
        items = StockItem.objects.filter(user=farm.owner)
        found = [i for i in items if common.matches(name, i.name)]
        item = None
        if found:
            item = common.find_one(items, 'name', name, 'Article')
        if item is None:
            if not incoming:
                raise ArgError(f"Aucun article « {name} » dans le stock.")
            unit = common.text(args, 'unite', "l'unité (kg, sacs, litres…)", 50)
            details = _rows(('Nouvel article', name), ('Entrée', f"{quantity:g} {unit}"))
            return {'id': None, 'name': name, 'unit': unit, 'delta': quantity}, f"Ajouter {name} au stock", details
        if not incoming and quantity > item.quantity:
            raise ArgError(f"Il ne reste que {item.quantity:g} {item.unit} de {item.name}.")
        delta = quantity if incoming else -quantity
        details = _rows(('Article', item.name), ('Entrée' if incoming else 'Sortie', f"{quantity:g} {item.unit}"),
                        ('Quantité', f"{item.quantity:g} → {item.quantity + delta:g} {item.unit}"))
        title = f"{'Entrée' if incoming else 'Sortie'} de stock : {item.name}"
        return {'id': str(item.id), 'name': item.name, 'unit': item.unit, 'delta': delta}, title, details

    @staticmethod
    def execute(farm, params):
        note = "Confirmé dans l'assistant web"
        if params['id'] is None:
            create_stock_item(farm.owner, params['name'], params['delta'], params['unit'], reason='manual', note=note)
            return f"{params['name']} ajouté au stock."
        item = StockItem.objects.select_for_update().filter(user=farm.owner, pk=params['id']).first()
        if item is None:
            raise ArgError("Cet article n'existe plus.")
        if item.quantity + params['delta'] < 0:
            raise ArgError(f"Il ne reste que {item.quantity:g} {item.unit}.")
        change_stock(item, item.quantity + params['delta'], reason='manual', note=note)
        return f"Stock de {item.name} : {item.quantity:g} {item.unit}."


@action('enregistrer_achat', "achat d'intrant ou de fourniture : entre en stock ET crée la dépense (ne pas ajouter enregistrer_depense). args: article*, quantite*, montant*, unite (si nouvel article), fournisseur, date")
class AddPurchase:
    @staticmethod
    def prepare(farm, args, today):
        supplier = common.find_one(Supplier.objects.filter(farm=farm), 'name', args['fournisseur'], 'Fournisseur') \
            if args.get('fournisseur') else None
        data = {'item_name': common.text(args, 'article', "l'article acheté", 255),
                'quantity': float(common.number(args, 'quantite', 'La quantité')),
                'amount': str(common.number(args, 'montant', 'Le montant')),
                'unit': common.text(args, 'unite', max_length=50),
                'supplier': str(supplier.id) if supplier else None,
                'date': common.date(args, 'date', today).isoformat()}
        valid = _valid(PurchaseSerializer(data=data, context=_farm_context(farm))).validated_data
        data.update(item_name=valid['item_name'], unit=valid['unit'])
        details = _rows(('Article', data['item_name']), ('Quantité', f"{data['quantity']:g} {data['unit']}"),
                        ('Montant', fcfa(data['amount'])), ('Fournisseur', supplier.name if supplier else None),
                        ('Date', french_date(data['date'])))
        return data, f"Enregistrer un achat : {data['item_name']}", details

    @staticmethod
    def execute(farm, params):
        purchase = _valid(PurchaseSerializer(data=params, context=_farm_context(farm))).save(farm=farm)
        return f"Achat enregistré : stock augmenté et dépense de {fcfa(purchase.amount)} ajoutée."


@action('creer_tache', "ajoute une tâche au planning. args: titre*, date*, employe, parcelle, urgente (true|false), note")
class AddTask:
    @staticmethod
    def prepare(farm, args, today):
        due = common.date(args, 'date', None)
        if not due:
            raise ArgError("Il manque : la date de la tâche.")
        employee = _employee(farm, args) if args.get('employe') else None
        plot = _plot(farm, args.get('parcelle'))
        data = {'title': common.text(args, 'titre', 'la tâche à faire'), 'due_date': due.isoformat(),
                'employee': str(employee.id) if employee else None, 'plot': str(plot.id) if plot else None,
                'priority': 'high' if args.get('urgente') in (True, 'true', 'oui') else 'normal',
                'notes': common.text(args, 'note', max_length=500)}
        _valid(TaskSerializer(data=data, context=_farm_context(farm)))
        details = _rows(('Tâche', data['title']), ('Pour le', french_date(due)),
                        ('Qui', employee.full_name if employee else None), ('Parcelle', plot.name if plot else None),
                        ('Priorité', 'Urgente' if data['priority'] == 'high' else None))
        return data, f"Ajouter la tâche : {data['title']}", details

    @staticmethod
    def execute(farm, params):
        _valid(TaskSerializer(data=params, context=_farm_context(farm))).save(farm=farm)
        return f"Tâche « {params['title']} » ajoutée au planning."


@action('terminer_tache', "marque une tâche comme faite. args: tache*")
class FinishTask:
    @staticmethod
    def prepare(farm, args, today):
        task = common.find_one(farm.tasks.exclude(status='done'), 'title',
                               common.text(args, 'tache', 'la tâche'), 'Tâche')
        details = _rows(('Tâche', task.title), ('Prévue le', french_date(task.due_date)))
        return {'id': str(task.id)}, f"Terminer la tâche : {task.title}", details

    @staticmethod
    def execute(farm, params):
        task = _saved(Task, farm, params['id'], 'Cette tâche')
        task.status = 'done'
        task.save(update_fields=['status'])
        return f"Tâche « {task.title} » terminée."


@action('creer_facture', "facture à un client (pas encore payée). args: client*, designation*, quantite*, prix_unitaire*, date, telephone")
class AddInvoice:
    @staticmethod
    def prepare(farm, args, today):
        data = {'client_name': common.text(args, 'client', 'le nom du client', 160),
                'label': common.text(args, 'designation', 'ce qui est facturé', 255),
                'quantity': str(common.number(args, 'quantite', 'La quantité')),
                'unit_price': str(common.number(args, 'prix_unitaire', 'Le prix unitaire')),
                'date': common.date(args, 'date', today).isoformat(),
                'client_phone': common.text(args, 'telephone', max_length=30)}
        _valid(InvoiceSerializer(data=data, context=_farm_context(farm)))
        total = float(data['quantity']) * float(data['unit_price'])
        details = _rows(('Client', data['client_name']), ('Désignation', data['label']), ('Total', fcfa(total)),
                        ('Date', french_date(data['date'])))
        return data, f"Créer une facture de {fcfa(total)} pour {data['client_name']}", details

    @staticmethod
    def execute(farm, params):
        invoice = _valid(InvoiceSerializer(data=params, context=_farm_context(farm))).save(farm=farm)
        return f"Facture {invoice.number} créée."


def prepare(farm, name, args, today):
    if name not in ACTIONS:
        raise ArgError(f"Action impossible : {name}.")
    params, title, details = ACTIONS[name][0](farm, args if isinstance(args, dict) else {}, today)
    return Prepared(name, params, title[:200], details)


@transaction.atomic
def execute(farm, name, params):
    if name not in ACTIONS:
        raise ArgError("Cette action n'existe plus.")
    return ACTIONS[name][1](farm, params)
