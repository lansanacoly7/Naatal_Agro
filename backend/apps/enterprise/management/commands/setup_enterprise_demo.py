"""
Données de DÉMONSTRATION de l'espace « Grandes exploitations » (développement uniquement).

Complète le compte de démonstration créé par ``setup_demo`` avec une grande exploitation fictive : parcelles,
grandes cultures, employés, matériel, salaires versés, entretiens, ventes et dépenses sur 12 mois. Toutes les valeurs
sont FICTIVES et déterministes ; l'exploitation porte ``is_demo=True`` pour que l'interface l'annonce comme telle.

Relancer la commande remplace l'exploitation de démonstration précédente (et tout ce qui lui est rattaché).
"""
import datetime
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.agriculture.models import Activity, AgronomicGuide, Crop, Harvest
from apps.finances.models import Sale, Transaction
from apps.inventory.models import StockItem
from apps.users.management.commands.setup_demo import DEMO_PASS, DEMO_PHONE

from ...models import Employee, Equipment, Farm, MaintenanceRecord, PayrollPayment, Plot

User = get_user_model()
D = Decimal
MONTHS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre',
          'novembre', 'décembre']
DEMO_CROP_TAG = "[démo exploitation]"

# (parcelle, surface ha, lat, lng, sol, irrigation)
PLOTS = [
    ("Bloc Nord — Céréales", D('24'), D('14.7432'), D('-17.1601'), 'dior', 'pluvial'),
    ("Bloc Est — Arachide", D('18'), D('14.7365'), D('-17.1458'), 'dior', 'pluvial'),
    ("Périmètre maraîcher", D('8.5'), D('14.7248'), D('-17.1720'), 'argilo_limoneux', 'goutte_a_goutte'),
    ("Rizière du bas-fond", D('12'), D('14.7120'), D('-17.1580'), 'deck', 'gravitaire'),
    ("Verger de mangues", D('6'), D('14.7302'), D('-17.1834'), 'deck_dior', 'aspersion'),
    ("Parcelle d'essai", D('2.5'), D('14.7190'), D('-17.1902'), 'sale', 'manuel'),
]

# (nom, type, guide, parcelle, surface, jours depuis semis, cycle jours, statut,
#  [(jours avant aujourd'hui, quantité kg)], prix FCFA/kg, [(jours, activité, coût)])
CROPS = [
    ("Mil Souna 3", "Mil", 'mil', 0, 24, 170, 120, 'harvested',
     [(45, 26400)], 250, [(168, "Labour et semis", 480000), (140, "Engrais NPK", 720000), (110, "Sarclage", 360000)]),
    ("Arachide 55-437", "Arachide", 'arachide', 1, 18, 150, 105, 'harvested',
     [(40, 21600)], 420, [(148, "Semences certifiées", 810000), (120, "Traitement fongicide", 270000)]),
    ("Oignon Violet de Galmi", "Oignon", 'oignon', 2, 5, 70, 110, 'active',
     [], 0, [(68, "Repiquage", 350000), (40, "Fertilisation", 230000), (12, "Traitement insecticide", 95000)]),
    ("Tomate Mongal", "Tomate", 'tomate', 2, 3.5, 95, 105, 'active',
     [(12, 18500)], 230, [(94, "Plants et tuteurage", 290000), (60, "Fertigation", 180000)]),
    ("Riz Sahel 108", "Riz", 'riz', 3, 12, 115, 135, 'active',
     [], 0, [(113, "Planage et repiquage", 640000), (80, "Urée", 410000), (35, "Désherbage", 220000)]),
    ("Mangue Kent", "Mangue", 'mangue', 4, 6, 300, 330, 'active',
     [(160, 32000)], 310, [(200, "Taille et traitement", 260000), (120, "Récolte et conditionnement", 340000)]),
]

# (nom, poste, contrat, base de paie, taux, jours/mois, parcelle, embauche (jours), actif)
EMPLOYEES = [
    ("Abdoulaye Diop", "Chef d'exploitation", 'cdi', 'monthly', 350000, None, None, 1500, True),
    ("Aminata Sarr", "Comptable", 'cdi', 'monthly', 280000, None, None, 900, True),
    ("Cheikh Fall", "Chef de culture céréales", 'cdi', 'monthly', 220000, None, 0, 1100, True),
    ("Mariama Ba", "Cheffe du maraîchage", 'cdi', 'monthly', 210000, None, 2, 700, True),
    ("Ibrahima Ndiaye", "Tractoriste", 'cdd', 'monthly', 175000, None, 0, 400, True),
    ("Fatou Cissé", "Technicienne irrigation", 'cdd', 'monthly', 185000, None, 3, 300, True),
    ("Moussa Sow", "Gardien", 'cdi', 'monthly', 110000, None, None, 1300, True),
    ("Ousseynou Gaye", "Ouvrier agricole", 'saisonnier', 'daily', 4000, 24, 1, 120, True),
    ("Khady Faye", "Ouvrière maraîchère", 'journalier', 'daily', 3500, 22, 2, 90, True),
    ("Pape Thiam", "Ouvrier rizière", 'journalier', 'daily', 3500, None, 3, 60, True),
    ("Lamine Diallo", "Ouvrier agricole", 'saisonnier', 'daily', 4000, 20, 0, 400, False),
]

# (nom, type, état, achat (jours), prix, prochaine maintenance (jours, négatif = en retard), [(jours, entretien, coût)])
EQUIPMENT = [
    ("Tracteur Massey Ferguson 375", 'tracteur', 'bon', 1400, 18500000, 25,
     [(150, "Vidange et filtres", 85000), (40, "Remplacement des pneus avant", 420000)]),
    ("Tracteur Mahindra 575", 'tracteur', 'moyen', 900, 12800000, -6, [(200, "Révision moteur", 310000)]),
    ("Motopompe Honda 3 pouces", 'pompe', 'bon', 500, 650000, 12, [(90, "Changement de joints", 35000)]),
    ("Réseau goutte-à-goutte 8 ha", 'irrigation', 'bon', 700, 4200000, 60, [(70, "Nettoyage des goutteurs", 60000)]),
    ("Pulvérisateur à dos 16 L (x6)", 'pulverisateur', 'moyen', 400, 210000, None, []),
    ("Batteuse à mil", 'batteuse', 'panne', 1200, 2300000, -20, [(50, "Diagnostic courroie", 25000)]),
    ("Remorque 5 tonnes", 'remorque', 'bon', 1000, 1900000, 90, []),
    ("Pick-up Toyota Hilux", 'vehicule', 'bon', 600, None, 18, [(110, "Vidange", 65000), (20, "Plaquettes de frein", 90000)]),
]

# Ventes complémentaires des 12 derniers mois (jours avant aujourd'hui, culture, kg, prix, acheteur)
EXTRA_SALES = [
    (330, "Mil Souna 3", 9000, 240, "Moulin Sentenac"),
    (300, "Arachide 55-437", 12000, 400, "SONACOS"),
    (250, "Mangue Kent", 20000, 290, "Exportateur Niayes Fruits"),
    (210, "Tomate Mongal", 14000, 210, "SOCAS"),
    (35, "Mil Souna 3", 15000, 255, "Moulin Sentenac"),
    (30, "Arachide 55-437", 16000, 430, "SONACOS"),
    (8, "Tomate Mongal", 9000, 240, "Bana-bana du MIN de Diamniadio"),
]

# Dépenses générales non rattachées à une culture (jours, libellé, montant, catégorie)
GENERAL_EXPENSES = [
    (340, "Carburant tracteurs (gasoil)", 420000, 'carburant_transport'),
    (280, "Transport des récoltes vers Dakar", 260000, 'carburant_transport'),
    (230, "Facture électricité station de pompage", 185000, 'irrigation'),
    (170, "Carburant tracteurs (gasoil)", 390000, 'carburant_transport'),
    (130, "Sacs et emballages", 145000, 'stockage'),
    (75, "Facture électricité station de pompage", 210000, 'irrigation'),
    (25, "Carburant tracteurs (gasoil)", 360000, 'carburant_transport'),
    # Année précédente
    (395, "Carburant tracteurs (gasoil)", 380000, 'carburant_transport'),
    (410, "Main-d'œuvre saisonnière récolte", 2400000, 'main_oeuvre'),
    (450, "Engrais NPK et urée", 1650000, 'engrais'),
    (480, "Semences certifiées", 1100000, 'semences'),
]

# Période précédente (l'année d'avant) : pour la comparaison de périodes
PREVIOUS_YEAR = [
    (400, "Arachide 55-437", 30000, 380, "SONACOS"),
    (420, "Mil Souna 3", 20000, 230, "Moulin Sentenac"),
]


class Command(BaseCommand):
    help = "Crée une grande exploitation FICTIVE sur le compte de démonstration (développement uniquement)."

    def add_arguments(self, parser):
        parser.add_argument('--with-base-demo', action='store_true',
                            help="Lance d'abord setup_demo (recrée le compte de démonstration).")

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Refusé : données FICTIVES, réservées au développement (DEBUG est faux).")
        if options['with_base_demo'] or not User.objects.filter(username=DEMO_PHONE).exists():
            call_command('setup_demo', stdout=self.stdout)
        user = User.objects.get(username=DEMO_PHONE)
        today = datetime.date.today()

        def ago(days):
            return today - datetime.timedelta(days=days)

        with transaction.atomic():
            # Repartir de zéro : l'exploitation (cascade + dépenses liées) et les cultures de démo précédentes
            Farm.objects.filter(owner=user).delete()
            for crop in Crop.objects.filter(user=user, location__endswith=DEMO_CROP_TAG):
                Transaction.objects.filter(crop=crop).delete()
                Sale.objects.filter(crop=crop).delete()
                crop.delete()
            Transaction.objects.filter(user=user, description__endswith=DEMO_CROP_TAG).delete()

            farm = Farm.objects.create(owner=user, name="Domaine agricole de Diamniadio (démo)",
                                       region="Dakar — Diamniadio", is_demo=True)
            plots = [Plot.objects.create(farm=farm, name=n, area_ha=a, latitude=lat, longitude=lng, soil_type=s,
                                         irrigation=i) for n, a, lat, lng, s, i in PLOTS]

            crops = {}
            for (name, kind, slug, plot_i, area, since, cycle, status, harvests, price, activities) in CROPS:
                crop = Crop.objects.create(
                    user=user, name=name, crop_type=kind, area_size=area,
                    location=f"{PLOTS[plot_i][0]} {DEMO_CROP_TAG}",
                    planting_date=ago(since), expected_harvest_date=ago(since) + datetime.timedelta(days=cycle),
                    status=status, guide=AgronomicGuide.objects.filter(slug=slug).first())
                plots[plot_i].crops.add(crop)
                crops[name] = crop
                for days, label, cost in activities:
                    Activity.objects.create(crop=crop, activity_type=label, date=ago(days), cost=D(cost))
                for days, qty in harvests:
                    Harvest.objects.create(user=user, crop=crop, date=ago(days), quantity=qty, unit='kg')
                    # Environ 70 % de la récolte vendue à la récolte
                    self._sale(user, crop, ago(days - 2), round(qty * 0.7), price, "Grossiste du MIN de Diamniadio")

            for days, crop_name, qty, price, buyer in EXTRA_SALES + PREVIOUS_YEAR:
                self._sale(user, crops[crop_name], ago(days), qty, price, buyer)

            for days, label, amount, category in GENERAL_EXPENSES:
                Transaction.objects.create(user=user, transaction_type='expense', amount=D(amount), date=ago(days),
                                           description=f"{label} {DEMO_CROP_TAG}", category=category)

            employees = []
            for (name, position, contract, basis, rate, days, plot_i, hired, active) in EMPLOYEES:
                employees.append(Employee.objects.create(
                    farm=farm, full_name=name, position=position, contract_type=contract, pay_basis=basis,
                    pay_rate=D(rate), days_per_month=days, plot=plots[plot_i] if plot_i is not None else None,
                    hire_date=ago(hired), is_active=active, phone=f"+22177{(len(employees) * 137 + 1000000):07d}"))

            # Salaires versés le dernier jour ouvré de chacun des 11 derniers mois
            for back in range(11, 0, -1):
                month_end = (today.replace(day=1) - datetime.timedelta(days=1))
                for _ in range(back - 1):
                    month_end = month_end.replace(day=1) - datetime.timedelta(days=1)
                label = f"{MONTHS[month_end.month - 1]} {month_end.year}"
                for e in employees:
                    if e.hire_date and e.hire_date > month_end:
                        continue
                    if not e.is_active and back < 4:
                        continue  # parti il y a trois mois
                    worked = e.days_per_month or 18
                    amount = e.pay_rate if e.pay_basis == 'monthly' else e.pay_rate * worked
                    PayrollPayment.objects.create(farm=farm, employee=e, date=month_end, period_label=label,
                                                  days_worked=None if e.pay_basis == 'monthly' else worked,
                                                  amount=amount)

            for (name, kind, condition, bought, price, next_days, records) in EQUIPMENT:
                eq = Equipment.objects.create(
                    farm=farm, name=name, equipment_type=kind, condition=condition, purchase_date=ago(bought),
                    purchase_price=D(price) if price else None,
                    next_maintenance_date=today + datetime.timedelta(days=next_days) if next_days is not None else None)
                for days, label, cost in records:
                    MaintenanceRecord.objects.create(farm=farm, equipment=eq, date=ago(days), description=label,
                                                     cost=D(cost))

            StockItem.objects.filter(user=user, name__in=["Mil (grains)", "Riz paddy (semences)", "Engrais NPK 15-15-15"]).delete()
            StockItem.objects.create(user=user, name="Mil (grains)", quantity=7900, unit="kg")
            StockItem.objects.create(user=user, name="Riz paddy (semences)", quantity=120, unit="kg", alert_status=True)
            StockItem.objects.create(user=user, name="Engrais NPK 15-15-15", quantity=6, unit="sacs", alert_status=True)

        self.stdout.write(self.style.SUCCESS("Exploitation de démonstration créée (valeurs FICTIVES)."))
        self.stdout.write(f"  {len(plots)} parcelles, {len(crops)} cultures, {len(employees)} employés, "
                          f"{farm.equipment.count()} matériels, {farm.payroll_payments.count()} salaires versés.")
        self.stdout.write(self.style.SUCCESS(f"  Connexion : {DEMO_PHONE} / {DEMO_PASS}"))

    @staticmethod
    def _sale(user, crop, date, qty, price, buyer):
        sale = Sale.objects.create(user=user, crop=crop, product_name=crop.name, quantity_sold=qty,
                                   price_per_unit=D(price), date=date, buyer=buyer)
        Transaction.objects.create(user=user, transaction_type='income', amount=D(str(sale.total_revenue)),
                                   date=date, description=f"Vente de {crop.name} ({qty} kg)", sale=sale)
