"""
Données de DÉMONSTRATION de l'espace « Grandes exploitations » (développement uniquement).

Complète le compte de démonstration créé par ``setup_demo`` avec une grande entreprise agricole fictive : 40 parcelles
(environ 550 ha), trois années de campagnes, 120 employés et leur paie, 40 matériels et leurs entretiens, ventes,
dépenses et stocks. Toutes les valeurs sont FICTIVES et déterministes (tirage à graine fixe) ; l'exploitation porte
``is_demo=True`` pour que l'interface l'annonce comme telle.

Relancer la commande remplace l'exploitation de démonstration précédente (et tout ce qui lui est rattaché).
"""
import datetime
import random
import uuid
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from apps.agriculture.models import Activity, AgronomicGuide, Crop, Harvest
from apps.finances.categories import infer_activity_category
from apps.finances.models import Sale, Transaction
from apps.inventory.models import StockItem
from apps.users.management.commands.setup_demo import DEMO_PASS, DEMO_PHONE

from ...models import Employee, Equipment, Farm, MaintenanceRecord, PayrollPayment, Plot

User = get_user_model()
D = Decimal
MONTHS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre',
          'novembre', 'décembre']
OLD_DEMO_TAG = "[démo exploitation]"  # marque des anciennes versions, à nettoyer
MONTHS_SHORT = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']
SEED = 2026
YEARS = 3

# clé : (libellé, variété, fiche, cycle jours, rendement kg/ha, prix FCFA/kg, coût FCFA/ha)
CROP_KINDS = {
    'mil': ("Mil", "Mil Souna 3", 'mil', 110, 1200, 270, 125_000),
    'arachide': ("Arachide", "Arachide 55-437", 'arachide', 105, 1500, 420, 235_000),
    'mais': ("Maïs", "Maïs Obatampa", 'mais', 110, 3600, 250, 410_000),
    'niebe': ("Niébé", "Niébé Yacine", 'niebe', 75, 900, 520, 145_000),
    'riz': ("Riz", "Riz Sahel 108", 'riz-irrigue', 125, 5600, 225, 640_000),
    'oignon': ("Oignon", "Oignon Violet de Galmi", 'oignon', 115, 22_000, 215, 1_850_000),
    'tomate': ("Tomate", "Tomate Mongal", 'tomate-industrielle', 100, 24_000, 190, 1_950_000),
    'pomme_de_terre': ("Pomme de terre", "Pomme de terre Sahel", 'pomme-de-terre', 95, 19_000, 260, 2_350_000),
    'chou': ("Chou", "Chou KK Cross", 'chou', 85, 24_000, 150, 1_300_000),
    'pasteque': ("Pastèque", "Pastèque Kaolack", 'pasteque', 80, 23_000, 110, 850_000),
    'piment': ("Piment", "Piment Safi", 'piment', 120, 7_500, 520, 1_650_000),
    'mangue': ("Mangue", "Mangue Kent", 'mangue', 170, 8_000, 300, 690_000),
}

# zone : (préfixe, nombre, surface min/max, sol, irrigation, [(mois de semis, cultures possibles)])
ZONES = [
    ("Grandes cultures", 14, (18, 28), 'dior', 'pluvial', [(7, ['mil', 'arachide', 'mais', 'niebe'])]),
    ("Maraîchage", 12, (3.5, 6.5), 'argilo_limoneux', 'goutte_a_goutte',
     [(10, ['oignon', 'tomate', 'pomme_de_terre', 'chou']), (3, ['pasteque', 'piment', 'tomate'])]),
    ("Rizière", 8, (12, 18), 'deck', 'gravitaire', [(2, ['riz']), (7, ['riz'])]),
    ("Verger", 6, (9, 14), 'deck_dior', 'aspersion', [(1, ['mangue'])]),
]

FIRST_NAMES = ["Abdoulaye", "Aminata", "Cheikh", "Mariama", "Ibrahima", "Fatou", "Moussa", "Ousseynou", "Khady", "Pape",
               "Lamine", "Awa", "Modou", "Astou", "Serigne", "Ndeye", "Mamadou", "Coumba", "Alioune", "Bineta",
               "Souleymane", "Rokhaya", "El Hadji", "Maïmouna", "Babacar", "Seynabou", "Idrissa", "Adja", "Boubacar",
               "Diarra"]
LAST_NAMES = ["Diop", "Ndiaye", "Fall", "Sarr", "Ba", "Sow", "Faye", "Gaye", "Cissé", "Thiam", "Diallo", "Seck", "Mbaye",
              "Diouf", "Sy", "Kane", "Wade", "Niang", "Sène", "Guèye"]

# (poste, nombre, contrat, base de paie, taux min, taux max, zone d'affectation)
POSITIONS = [
    ("Directeur d'exploitation", 1, 'cdi', 'monthly', 750_000, 750_000, None),
    ("Responsable administratif et financier", 1, 'cdi', 'monthly', 520_000, 520_000, None),
    ("Comptable", 3, 'cdi', 'monthly', 260_000, 320_000, None),
    ("Ingénieur agronome", 3, 'cdi', 'monthly', 420_000, 480_000, None),
    ("Chef de culture", 8, 'cdi', 'monthly', 210_000, 270_000, 'any'),
    ("Technicien irrigation", 8, 'cdd', 'monthly', 160_000, 200_000, 'any'),
    ("Tractoriste", 9, 'cdd', 'monthly', 150_000, 190_000, 'Grandes cultures'),
    ("Chauffeur", 5, 'cdi', 'monthly', 130_000, 160_000, None),
    ("Magasinier", 4, 'cdi', 'monthly', 135_000, 170_000, None),
    ("Mécanicien", 3, 'cdi', 'monthly', 175_000, 220_000, None),
    ("Gardien", 7, 'cdi', 'monthly', 90_000, 115_000, 'any'),
    ("Ouvrier agricole", 38, 'saisonnier', 'daily', 3_500, 4_500, 'any'),
    ("Ouvrier maraîcher", 20, 'journalier', 'daily', 3_000, 4_000, 'Maraîchage'),
    ("Ouvrier rizière", 8, 'journalier', 'daily', 3_000, 4_000, 'Rizière'),
    ("Stagiaire agronomie", 2, 'stagiaire', 'monthly', 60_000, 60_000, None),
]

# (nom, type, quantité, prix min, prix max)
EQUIPMENT_KINDS = [
    ("Tracteur Massey Ferguson 375", 'tracteur', 4, 17_000_000, 20_000_000),
    ("Tracteur Mahindra 575", 'tracteur', 3, 11_500_000, 13_500_000),
    ("Motoculteur Kubota", 'motoculteur', 3, 2_100_000, 2_600_000),
    ("Motopompe Honda 3 pouces", 'pompe', 7, 550_000, 800_000),
    ("Réseau goutte-à-goutte", 'irrigation', 5, 2_800_000, 4_500_000),
    ("Pulvérisateur tracté 600 L", 'pulverisateur', 4, 900_000, 1_400_000),
    ("Remorque 5 tonnes", 'remorque', 4, 1_700_000, 2_200_000),
    ("Pick-up Toyota Hilux", 'vehicule', 3, 14_000_000, 19_000_000),
    ("Camion Isuzu 10 tonnes", 'vehicule', 2, 22_000_000, 27_000_000),
    ("Batteuse à mil et riz", 'batteuse', 3, 2_000_000, 3_400_000),
    ("Groupe électrogène 30 kVA", 'autre', 2, 3_200_000, 4_000_000),
]
MAINTENANCE_LABELS = ["Vidange et filtres", "Révision générale", "Remplacement de pièces d'usure",
                      "Réparation hydraulique", "Nettoyage et graissage", "Changement de pneus"]

# (libellé, montant mensuel moyen, catégorie)
MONTHLY_EXPENSES = [
    ("Gasoil tracteurs et véhicules", 2_300_000, 'carburant_transport'),
    ("Électricité des stations de pompage", 1_250_000, 'irrigation'),
    ("Transport des récoltes vers Dakar", 900_000, 'carburant_transport'),
    ("Sacs, caisses et emballages", 650_000, 'stockage'),
    ("Entretien des bâtiments et magasins", 400_000, 'autre'),
]

BUYERS = {
    'mil': ["Moulin Sentenac", "NMA Sanders"], 'arachide': ["SONACOS", "COPEOL"], 'mais': ["NMA Sanders", "AVISEN"],
    'riz': ["Riziers de la Vallée", "Grossiste Thiaroye"], 'mangue': ["Niayes Fruits Export", "Grossiste Sandaga"],
    'tomate': ["SOCAS", "Marché Thiaroye"], 'oignon': ["Marché Thiaroye", "Grossiste Sandaga"],
}
DEFAULT_BUYERS = ["Marché de Diamniadio", "Marché Thiaroye", "Auchan Sénégal"]

# (nom, quantité, unité, en alerte)
STOCK = [
    ("Engrais NPK 15-15-15", 42, "sacs", True), ("Urée 46 %", 160, "sacs", False),
    ("Semences d'arachide 55-437", 3200, "kg", False), ("Semences de riz Sahel 108", 450, "kg", True),
    ("Semences de mil Souna 3", 380, "kg", False), ("Semences d'oignon Violet de Galmi", 14, "kg", True),
    ("Semences de tomate Mongal", 9, "kg", False), ("Fongicide (mancozèbe)", 65, "kg", False),
    ("Insecticide autorisé", 18, "L", True), ("Herbicide riz", 120, "L", False),
    ("Compost", 85, "tonnes", False), ("Gasoil", 2600, "L", False), ("Huile moteur", 140, "L", False),
    ("Sacs de 50 kg vides", 5200, "unités", False), ("Caisses plastiques", 1400, "unités", False),
    ("Gaines goutte-à-goutte", 22, "rouleaux", False), ("Mil (grains)", 48_000, "kg", False),
    ("Arachide coque", 26_000, "kg", False), ("Riz paddy", 91_000, "kg", False), ("Oignon", 18_500, "kg", False),
]


class Command(BaseCommand):
    help = "Crée une grande entreprise agricole FICTIVE sur le compte de démonstration (développement uniquement)."

    def add_arguments(self, parser):
        parser.add_argument('--with-base-demo', action='store_true',
                            help="Lance d'abord setup_demo (recrée le compte de démonstration).")

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Refusé : données FICTIVES, réservées au développement (DEBUG est faux).")
        if options['with_base_demo'] or not User.objects.filter(username=DEMO_PHONE).exists():
            call_command('setup_demo', stdout=self.stdout)
        self.user = User.objects.get(username=DEMO_PHONE)
        self.today = datetime.date.today()
        self.rng = random.Random(SEED)

        with transaction.atomic():
            self._clear()
            self.farm = Farm.objects.create(owner=self.user, name="Domaine agricole de Diamniadio (démo)",
                                            region="Dakar — Diamniadio", is_demo=True)
            plots = self._plots()
            crops = self._campaigns(plots)
            employees = self._employees(plots)
            payments = self._payroll(employees)
            equipment = self._equipment()
            self._general_expenses()
            self._stock()
            self._purchases()
            self._tasks()
            self._office()

        area = sum(p.area_ha for p, _ in plots)
        self.stdout.write(self.style.SUCCESS("Exploitation de démonstration créée (valeurs FICTIVES)."))
        self.stdout.write(f"  {len(plots)} parcelles ({area} ha), {crops} cultures sur {YEARS} ans, "
                          f"{len(employees)} employés, {payments} salaires versés, {equipment} matériels.")
        self.stdout.write(self.style.SUCCESS(f"  Connexion : {DEMO_PHONE} / {DEMO_PASS}"))

    # ------------------------------------------------------------------------------------------------------------
    def _ago(self, days):
        return self.today - datetime.timedelta(days=days)

    def _around(self, value, spread=0.12):
        """Valeur autour d'une moyenne, arrondie."""
        return value * self.rng.uniform(1 - spread, 1 + spread)

    def _round(self, value, step=500):
        return D(int(round(value / step) * step))

    def _clear(self):
        """Repartir de zéro sans toucher aux autres données du compte."""
        ids = list(Crop.objects.filter(
            Q(enterprise_plots__farm__owner=self.user, enterprise_plots__farm__is_demo=True)
            | Q(user=self.user, location__endswith=OLD_DEMO_TAG)).values_list('id', flat=True))
        Farm.objects.filter(owner=self.user).delete()
        Transaction.objects.filter(crop_id__in=ids).delete()
        Sale.objects.filter(crop_id__in=ids).delete()
        Crop.objects.filter(id__in=ids).delete()
        Transaction.objects.filter(
            Q(description__endswith=OLD_DEMO_TAG) | Q(description__in=[e[0] for e in MONTHLY_EXPENSES]),
            user=self.user).delete()
        StockItem.objects.filter(user=self.user, name__in=[s[0] for s in STOCK]).delete()

    def _plots(self):
        plots = []
        for zone_index, (zone, count, (low, high), soil, irrigation, seasons) in enumerate(ZONES):
            for n in range(1, count + 1):
                area = D(str(round(self.rng.uniform(low, high), 1)))
                # Chaque zone occupe son quartier autour de Diamniadio
                lat = 14.7214 + (0.022 if zone_index in (0, 3) else -0.022) + self.rng.uniform(-0.014, 0.014)
                lng = -17.1650 + (0.024 if zone_index in (0, 1) else -0.024) + self.rng.uniform(-0.016, 0.016)
                plot = Plot.objects.create(
                    farm=self.farm, name=f"{zone} {n:02d}", area_ha=area, soil_type=soil, irrigation=irrigation,
                    latitude=D(f"{lat:.6f}"), longitude=D(f"{lng:.6f}"))
                plots.append((plot, seasons))
        return plots

    def _campaigns(self, plots):
        guides = {g.slug: g for g in AgronomicGuide.objects.all()}
        crops, activities, harvests, sales, txs, links = [], [], [], [], [], []
        for index, (plot, seasons) in enumerate(plots):
            for year in range(self.today.year - YEARS + 1, self.today.year + 1):
                for season_index, (month, choices) in enumerate(seasons):
                    planting = datetime.date(year, month, 1) + datetime.timedelta(days=self.rng.randint(0, 24))
                    if planting > self.today:
                        continue
                    key = choices[(index + year + season_index) % len(choices)]
                    kind, variety, slug, cycle, yield_ha, price, cost_ha = CROP_KINDS[key]
                    expected = planting + datetime.timedelta(days=cycle)
                    done = expected <= self.today
                    area = float(plot.area_ha)
                    crop = Crop(id=uuid.uuid4(), user=self.user,
                                name=f"{variety} · {plot.name} · {MONTHS_SHORT[planting.month - 1]} {year}",
                                crop_type=kind, area_size=area, location=plot.name, planting_date=planting,
                                expected_harvest_date=expected, status='harvested' if done else 'active',
                                guide=guides.get(slug))
                    crops.append(crop)
                    links.append(Plot.crops.through(plot_id=plot.id, crop_id=crop.id))

                    budget = self._around(cost_ha * area)
                    for offset, label, share in ((0, "Préparation du sol et semis", 0.30),
                                                 (25, "Engrais NPK", 0.28),
                                                 (50, "Traitement phytosanitaire", 0.14),
                                                 (75, "Désherbage et main-d'œuvre", 0.16),
                                                 (cycle, "Récolte et transport", 0.12)):
                        day = planting + datetime.timedelta(days=min(offset, cycle))
                        if day <= self.today:
                            activities.append(Activity(id=uuid.uuid4(), crop=crop, activity_type=label, date=day,
                                                       cost=self._round(budget * share)))
                    if not done:
                        continue
                    quantity = round(self._around(yield_ha * area, 0.18), -1)
                    harvests.append(Harvest(user=self.user, crop=crop, date=expected, quantity=quantity, unit='kg'))
                    # 92 % vendus en trois fois ; une vente future n'existe pas encore
                    for share, delay in ((0.45, 3), (0.30, 24), (0.17, 52)):
                        day = expected + datetime.timedelta(days=delay)
                        if day > self.today:
                            continue
                        sales.append(Sale(id=uuid.uuid4(), user=self.user, crop=crop, product_name=variety,
                                          quantity_sold=round(quantity * share, -1),
                                          price_per_unit=D(int(self._around(price, 0.1))), date=day,
                                          buyer=self.rng.choice(BUYERS.get(key, DEFAULT_BUYERS))))

        for a in activities:
            txs.append(Transaction(user=self.user, transaction_type='expense', amount=a.cost, date=a.date,
                                   description=f"Activité culture {a.crop.name} : {a.activity_type}",
                                   category=infer_activity_category(a.activity_type, ''), crop=a.crop, activity=a))
        for s in sales:
            txs.append(Transaction(user=self.user, transaction_type='income', amount=D(str(round(s.total_revenue, 2))),
                                   date=s.date, description=f"Vente de {s.crop.name}", crop=s.crop, sale=s))
        Crop.objects.bulk_create(crops)
        Plot.crops.through.objects.bulk_create(links)
        Activity.objects.bulk_create(activities)
        Harvest.objects.bulk_create(harvests)
        Sale.objects.bulk_create(sales)
        Transaction.objects.bulk_create(txs)
        return len(crops)

    def _employees(self, plots):
        by_zone = {}
        for plot, _ in plots:
            by_zone.setdefault(plot.name.rsplit(' ', 1)[0], []).append(plot)
        all_plots = [p for p, _ in plots]
        names = [f"{f} {l}" for f in FIRST_NAMES for l in LAST_NAMES]
        self.rng.shuffle(names)
        employees, number = [], 0
        for position, count, contract, basis, low, high, zone in POSITIONS:
            for _ in range(count):
                pool = all_plots if zone == 'any' else by_zone.get(zone) if zone else None
                number += 1
                days = None
                if basis == 'daily':
                    days = self.rng.randint(18, 25)
                employees.append(Employee(
                    id=uuid.uuid4(), farm=self.farm, full_name=names[number], position=position, contract_type=contract,
                    pay_basis=basis, pay_rate=self._round(self.rng.uniform(low, high), 500 if basis == 'monthly' else 100),
                    days_per_month=days, plot=pool[number % len(pool)] if pool else None,
                    hire_date=self._ago(self.rng.randint(1200, 2400) if contract == 'cdi' else self.rng.randint(60, 1000)),
                    # Quelques départs : ils restent dans l'historique
                    is_active=not (contract in ('saisonnier', 'journalier') and number % 17 == 0),
                    phone=f"+22177{1_000_000 + number * 137:07d}"))
        # Un journalier sans nombre de jours : son coût mensuel s'affiche « non calculable »
        next(e for e in reversed(employees) if e.pay_basis == 'daily' and e.is_active).days_per_month = None
        Employee.objects.bulk_create(employees)
        return employees

    def _payroll(self, employees):
        """Salaires versés à la fin de chacun des mois écoulés."""
        month_ends, cursor = [], self.today.replace(day=1) - datetime.timedelta(days=1)
        for _ in range(YEARS * 12 - 1):
            month_ends.append(cursor)
            cursor = cursor.replace(day=1) - datetime.timedelta(days=1)
        payments, txs = [], []
        for index, month_end in enumerate(month_ends):
            label = f"{MONTHS[month_end.month - 1]} {month_end.year}"
            for e in employees:
                if e.hire_date > month_end or (not e.is_active and index < 4):
                    continue
                # Les saisonniers ne travaillent pas en saison creuse
                if e.contract_type == 'saisonnier' and month_end.month in (2, 3, 4, 5):
                    continue
                worked = None
                amount = e.pay_rate
                if e.pay_basis == 'daily':
                    worked = max(8, (e.days_per_month or 20) - self.rng.randint(0, 4))
                    amount = e.pay_rate * worked
                tx = Transaction(id=uuid.uuid4(), user=self.user, transaction_type='expense', amount=amount,
                                 date=month_end, description=f"Salaire {e.full_name} ({label})", category='main_oeuvre')
                txs.append(tx)
                payments.append(PayrollPayment(farm=self.farm, employee=e, date=month_end, period_label=label,
                                               days_worked=worked, amount=amount, transaction=tx))
        Transaction.objects.bulk_create(txs, batch_size=500)
        PayrollPayment.objects.bulk_create(payments, batch_size=500)
        return len(payments)

    def _equipment(self):
        items, records, txs = [], [], []
        number = 0
        for name, kind, count, low, high in EQUIPMENT_KINDS:
            for n in range(1, count + 1):
                number += 1
                condition = 'panne' if number % 13 == 0 else 'moyen' if number % 4 == 0 else 'bon'
                bought = self.rng.randint(400, 2200)
                if number % 9 == 0:
                    upcoming = -self.rng.randint(3, 30)  # en retard
                elif number % 3 == 0:
                    upcoming = self.rng.randint(4, 28)
                else:
                    upcoming = self.rng.randint(35, 150)
                item = Equipment(
                    id=uuid.uuid4(), farm=self.farm, name=f"{name} n° {n}", equipment_type=kind, condition=condition,
                    purchase_date=self._ago(bought), purchase_price=self._round(self.rng.uniform(low, high), 50_000),
                    next_maintenance_date=self.today + datetime.timedelta(days=upcoming))
                items.append(item)
                day = self.rng.randint(10, 90)
                while day < min(bought, YEARS * 365):
                    cost = self._round(self.rng.uniform(35_000, max(60_000, low * 0.025)), 500)
                    label = self.rng.choice(MAINTENANCE_LABELS)
                    tx = Transaction(id=uuid.uuid4(), user=self.user, transaction_type='expense', amount=cost,
                                     date=self._ago(day), category='materiel',
                                     description=f"Entretien {item.name} : {label}")
                    txs.append(tx)
                    records.append(MaintenanceRecord(farm=self.farm, equipment=item, date=self._ago(day),
                                                     description=label, cost=cost, transaction=tx))
                    day += self.rng.randint(110, 210)
        Equipment.objects.bulk_create(items)
        Transaction.objects.bulk_create(txs, batch_size=500)
        MaintenanceRecord.objects.bulk_create(records, batch_size=500)
        return len(items)

    def _general_expenses(self):
        txs = []
        for month in range(YEARS * 12):
            for i, (label, amount, category) in enumerate(MONTHLY_EXPENSES):
                day = self._ago(month * 30 + 2 + i * 5)
                txs.append(Transaction(user=self.user, transaction_type='expense',
                                       amount=self._round(self._around(amount, 0.25), 1000), date=day,
                                       description=label, category=category))
        Transaction.objects.bulk_create(txs, batch_size=500)

    def _purchases(self):
        """Fournisseurs, seuils d'alerte et achats de démonstration (dépenses liées comprises)."""
        from ...models import Purchase, StockThreshold, Supplier

        farm = Farm.objects.get(owner=self.user)
        suppliers = [Supplier.objects.create(farm=farm, name=n, phone=p, products=v) for n, p, v in (
            ('SENCHIM', '33 839 90 00', 'Engrais et produits phytosanitaires'),
            ('Tropicasem', '33 859 11 22', 'Semences maraîchères'),
            ('SEDAB Agro', '33 827 44 10', 'Semences de riz et de maïs'),
            ('Total Énergies Diamniadio', '33 871 20 05', 'Gasoil et huiles'),
            ('Quincaillerie Ndiaye', '77 512 08 34', 'Outils, tuyaux, pièces'),
            ('Sacherie de Thiès', '77 640 19 75', 'Sacs et emballages'),
        )]
        items = list(StockItem.objects.filter(user=self.user, name__in=[s[0] for s in STOCK]).order_by('name'))
        for index, item in enumerate(items):
            # un article sur cinq est sous son seuil
            StockThreshold.objects.create(item=item, min_quantity=round(item.quantity * (1.3 if index % 5 == 0 else 0.4)))
        for n in range(24 if items else 0):
            item = items[n % len(items)]
            quantity = 5 + (n * 7) % 40
            Purchase.objects.create(farm=farm, supplier=suppliers[n % len(suppliers)], item=item, item_name=item.name,
                                    quantity=quantity, unit=item.unit, amount=quantity * (6000 + (n % 5) * 2500),
                                    date=datetime.date.today() - datetime.timedelta(days=6 + n * 14))

    def _tasks(self):
        from ...models import Task

        farm = Farm.objects.get(owner=self.user)
        plots = list(farm.plots.all())
        people = list(farm.employees.filter(is_active=True))
        titles = ['Désherber', 'Irriguer', "Épandre l'engrais", 'Traiter contre les ravageurs', 'Préparer la récolte',
                  'Réparer la clôture', 'Contrôler le goutte-à-goutte', 'Labourer', 'Semer la pépinière', 'Trier les semences']
        for n in range(36 if plots and people else 0):
            offset = n - 14  # des tâches passées, du jour et à venir
            status = 'done' if offset < -3 else 'doing' if -1 <= offset <= 1 else 'todo'
            plot = plots[(n * 7) % len(plots)]
            Task.objects.create(farm=farm, title=f"{titles[n % len(titles)]} — {plot.name}", plot=plot,
                                employee=people[(n * 11) % len(people)], status=status,
                                priority='high' if n % 7 == 0 else 'normal',
                                due_date=datetime.date.today() + datetime.timedelta(days=offset))

    def _office(self):
        """Factures clients, budget de l'année et présences du mois (démonstration)."""
        from apps.finances.categories import CATEGORY_CHOICES

        from ...extras import budget_rows
        from ...models import Attendance, BudgetLine, Invoice

        farm = Farm.objects.get(owner=self.user)
        today = datetime.date.today()
        clients = [('Auchan Sénégal', '33 869 70 00', 'Oignons violet de Galmi (kg)', 380),
                   ('SOCAS', '33 961 11 51', 'Tomate industrielle (kg)', 95),
                   ('Marché de Thiaroye — Mme Diop', '77 455 21 09', 'Riz paddy (kg)', 240),
                   ('Hôtel Terrou-Bi', '33 839 90 39', 'Légumes frais (cageots)', 9000),
                   ('Coopérative de Rufisque', '76 330 44 18', 'Maïs grain (kg)', 210)]
        for n in range(18):
            name, phone, label, price = clients[n % len(clients)]
            day = today - datetime.timedelta(days=4 + n * 11)
            Invoice.objects.create(farm=farm, number=f"F{day.year}-{900 - n:04d}", client_name=name, client_phone=phone,
                                   label=label, quantity=D(40 + (n * 37) % 900) if price > 1000 else D(800 + n * 150),
                                   unit_price=D(price), date=day, due_date=day + datetime.timedelta(days=30),
                                   paid_date=None if n % 3 == 0 else day + datetime.timedelta(days=12))
        spent = {r['category']: r['spent'] for r in budget_rows(farm, today.year)}
        for i, (code, _) in enumerate(CATEGORY_CHOICES):
            if spent.get(code):
                # Quelques catégories dépassées, pour montrer l'alerte
                BudgetLine.objects.create(farm=farm, year=today.year, category=code,
                                          amount=self._round(spent[code] * (0.92 if i % 3 == 0 else 1.15), 100000))
        workers = list(farm.employees.filter(is_active=True))
        marks = []
        for offset in range(today.day):
            day = today - datetime.timedelta(days=offset)
            if day.weekday() == 6:
                continue
            marks += [Attendance(farm=farm, employee=e, date=day) for k, e in enumerate(workers) if (k + offset) % 9]
        Attendance.objects.bulk_create(marks, batch_size=500)

    def _stock(self):
        for name, quantity, unit, alert in STOCK:
            StockItem.objects.create(user=self.user, name=name, quantity=quantity, unit=unit, alert_status=alert)
