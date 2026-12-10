import datetime
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from apps.agriculture.models import Activity, Crop, Harvest
from apps.ai_assistant import llm
from apps.finances.models import Sale, Transaction

from .models import Employee, Equipment, Farm, MaintenanceRecord, PayrollPayment, Plot

User = get_user_model()
TODAY = datetime.date.today()
BASE = '/api/enterprise/'


def make_user(name):
    return User.objects.create_user(username=name, password='Motdepasse123!', phone=f'+22177{abs(hash(name)) % 10**7:07d}')


def make_crop(user, name, area=2.0, **kwargs):
    return Crop.objects.create(
        user=user, name=name, crop_type='céréale', planting_date=TODAY - datetime.timedelta(days=60),
        expected_harvest_date=kwargs.pop('harvest', TODAY + datetime.timedelta(days=20)), area_size=area,
        location='Thiès', **kwargs)


class FarmLifecycleTests(APITestCase):
    def setUp(self):
        self.user = make_user('awa')
        self.client.force_authenticate(self.user)

    def test_anonymous_is_rejected(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(BASE + 'overview/').status_code, 401)

    def test_new_account_has_no_farm_and_gets_a_clear_404(self):
        response = self.client.get(BASE + 'farm/')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data['code'], 'no_farm')
        self.assertEqual(self.client.get(BASE + 'plots/').status_code, 404)

    def test_create_then_update_then_refuse_a_second_farm(self):
        created = self.client.post(BASE + 'farm/', {'name': 'Ferme de Mboro', 'region': 'Thiès'}, format='json')
        self.assertEqual(created.status_code, 201)
        self.assertEqual(self.client.patch(BASE + 'farm/', {'total_area_ha': '120'}, format='json').status_code, 200)
        self.assertEqual(Farm.objects.get(owner=self.user).total_area_ha, Decimal('120'))
        self.assertEqual(self.client.post(BASE + 'farm/', {'name': 'Autre'}, format='json').status_code, 409)

    def test_empty_farm_overview_is_not_calculable_rather_than_zero(self):
        self.client.post(BASE + 'farm/', {'name': 'Ferme vide'}, format='json')
        data = self.client.get(BASE + 'overview/').data
        self.assertEqual(data['finance']['current']['revenue'], 0)
        self.assertIsNone(data['finance']['current']['net_margin_pct'])
        self.assertIsNone(data['finance']['profit_per_ha'])
        self.assertIsNone(data['area_ha'])
        self.assertIsNone(data['workforce']['monthly_payroll'])
        self.assertIsNone(data['workforce']['labour_cost_per_ha'])
        self.assertIsNone(data['equipment']['purchase_value'])
        self.assertEqual(data['plots'], [])
        self.assertEqual(data['alerts'], [])

    def test_invalid_period_is_refused(self):
        self.client.post(BASE + 'farm/', {'name': 'Ferme'}, format='json')
        self.assertEqual(self.client.get(BASE + 'overview/?start=2026-05-01&end=2026-01-01').status_code, 400)
        self.assertEqual(self.client.get(BASE + 'overview/?start=hier').status_code, 400)


class IsolationTests(APITestCase):
    """Une exploitation ne voit, ne modifie et ne référence jamais les données d'une autre."""

    def setUp(self):
        self.alice, self.bob = make_user('alice'), make_user('bob')
        self.farm_a = Farm.objects.create(owner=self.alice, name='Ferme A')
        self.farm_b = Farm.objects.create(owner=self.bob, name='Ferme B')
        self.crop_a = make_crop(self.alice, 'Oignon A')
        self.plot_a = Plot.objects.create(farm=self.farm_a, name='Parcelle A', area_ha=Decimal('5'))
        self.plot_a.crops.add(self.crop_a)
        self.employee_a = Employee.objects.create(farm=self.farm_a, full_name='Moussa A', position='Ouvrier',
                                                  contract_type='cdi', pay_rate=Decimal('80000'))
        self.equipment_a = Equipment.objects.create(farm=self.farm_a, name='Tracteur A', equipment_type='tracteur',
                                                    purchase_price=Decimal('9000000'))
        PayrollPayment.objects.create(farm=self.farm_a, employee=self.employee_a, date=TODAY, amount=Decimal('80000'))
        Sale.objects.create(user=self.alice, crop=self.crop_a, quantity_sold=100, price_per_unit=Decimal('500'), date=TODAY)
        self.client.force_authenticate(self.bob)

    def test_lists_only_show_own_records(self):
        for path in ('plots/', 'employees/', 'equipment/', 'payroll/', 'maintenance/'):
            with self.subTest(path=path):
                response = self.client.get(BASE + path)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data, [])

    def test_other_farm_records_are_404_for_read_update_delete(self):
        for path, obj in (('plots/', self.plot_a), ('employees/', self.employee_a), ('equipment/', self.equipment_a)):
            url = f'{BASE}{path}{obj.pk}/'
            with self.subTest(path=path):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.patch(url, {'name': 'piraté'}, format='json').status_code, 404)
                self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertTrue(Plot.objects.filter(pk=self.plot_a.pk, name='Parcelle A').exists())

    def test_cannot_reference_another_farm_objects(self):
        plot = self.client.post(BASE + 'plots/', {'name': 'P', 'area_ha': '2', 'crops': [str(self.crop_a.pk)]},
                                format='json')
        self.assertEqual(plot.status_code, 400)
        employee = self.client.post(BASE + 'employees/', {
            'full_name': 'X', 'position': 'Ouvrier', 'contract_type': 'cdd', 'pay_rate': '1000',
            'plot': str(self.plot_a.pk)}, format='json')
        self.assertEqual(employee.status_code, 400)
        payment = self.client.post(BASE + 'payroll/', {'employee': str(self.employee_a.pk), 'date': TODAY.isoformat(),
                                                       'amount': '1000'}, format='json')
        self.assertEqual(payment.status_code, 400)
        repair = self.client.post(BASE + 'maintenance/', {'equipment': str(self.equipment_a.pk), 'date': TODAY.isoformat(),
                                                          'description': 'Vidange', 'cost': '1000'}, format='json')
        self.assertEqual(repair.status_code, 400)

    def test_overview_and_report_contain_no_data_from_the_other_farm(self):
        data = self.client.get(BASE + 'overview/').data
        self.assertEqual(data['farm']['name'], 'Ferme B')
        self.assertEqual(data['finance']['current']['revenue'], 0)
        self.assertEqual(data['finance']['current']['expenses'], 0)
        self.assertEqual(data['crops'], [])
        self.assertEqual(data['workforce']['headcount'], 0)
        csv_text = self.client.get(BASE + 'reports/?export=csv').content.decode('utf-8')
        self.assertNotIn('Oignon A', csv_text)
        self.assertNotIn('Ferme A', csv_text)

    def test_ai_context_only_contains_own_farm(self):
        Plot.objects.create(farm=self.farm_b, name='Parcelle B', area_ha=Decimal('3'))
        captured = {}

        def fake_generate(request, user=None, budget=None):
            captured['prompt'] = request.prompt
            return llm.LLMResult('Réponse. Chiffres utilisés : surface_ha', llm.OK, 'test', 'm')

        with mock.patch('apps.enterprise.views.llm.generate', side_effect=fake_generate):
            response = self.client.post(BASE + 'ai/', {'question': 'Quelle parcelle est rentable ?'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Parcelle B', captured['prompt'])
        for foreign in ('Parcelle A', 'Oignon A', 'Moussa A', 'Tracteur A', 'Ferme A'):
            self.assertNotIn(foreign, captured['prompt'])


class AccountingTests(APITestCase):
    """Salaires et entretiens deviennent des dépenses, sans double comptage."""

    def setUp(self):
        self.user = make_user('fatou')
        self.farm = Farm.objects.create(owner=self.user, name='Ferme')
        self.client.force_authenticate(self.user)
        self.employee = Employee.objects.create(farm=self.farm, full_name='Ibrahima', position='Tractoriste',
                                                contract_type='cdi', pay_rate=Decimal('120000'))
        self.tractor = Equipment.objects.create(farm=self.farm, name='Tracteur', equipment_type='tracteur')

    def expenses(self):
        return self.client.get(BASE + 'overview/').data['finance']['current']['expenses']

    def test_payroll_creates_updates_and_deletes_one_expense(self):
        response = self.client.post(BASE + 'payroll/', {'employee': str(self.employee.pk), 'date': TODAY.isoformat(),
                                                        'amount': '120000', 'period_label': 'ce mois'}, format='json')
        self.assertEqual(response.status_code, 201)
        tx = Transaction.objects.get(user=self.user)
        self.assertEqual((tx.transaction_type, tx.category, tx.amount), ('expense', 'main_oeuvre', Decimal('120000')))
        self.assertEqual(self.expenses(), 120000)
        self.assertEqual(self.client.get(BASE + 'overview/').data['workforce']['paid_in_period'], 120000)

        self.client.patch(f"{BASE}payroll/{response.data['id']}/", {'amount': '100000'}, format='json')
        self.assertEqual(Transaction.objects.get(user=self.user).amount, Decimal('100000'))
        self.assertEqual(self.expenses(), 100000)

        self.client.delete(f"{BASE}payroll/{response.data['id']}/")
        self.assertFalse(Transaction.objects.filter(user=self.user).exists())

    def test_maintenance_expense_and_cascade_on_equipment_deletion(self):
        self.client.post(BASE + 'maintenance/', {'equipment': str(self.tractor.pk), 'date': TODAY.isoformat(),
                                                 'description': 'Vidange', 'cost': '35000'}, format='json')
        tx = Transaction.objects.get(user=self.user)
        self.assertEqual(tx.category, 'materiel')
        overview = self.client.get(BASE + 'overview/').data
        self.assertEqual(overview['finance']['current']['expenses'], 35000)
        self.assertEqual(overview['equipment']['maintenance_cost_in_period'], 35000)
        self.client.delete(f'{BASE}equipment/{self.tractor.pk}/')
        self.assertFalse(Transaction.objects.filter(user=self.user).exists())
        self.assertFalse(MaintenanceRecord.objects.exists())

    def test_zero_or_negative_amounts_are_refused(self):
        response = self.client.post(BASE + 'payroll/', {'employee': str(self.employee.pk), 'date': TODAY.isoformat(),
                                                        'amount': '0'}, format='json')
        self.assertEqual(response.status_code, 400)


class IndicatorTests(APITestCase):
    def setUp(self):
        self.user = make_user('mamadou')
        self.farm = Farm.objects.create(owner=self.user, name='Ferme du Saloum', region='Kaolack')
        self.client.force_authenticate(self.user)
        self.mil = make_crop(self.user, 'Mil', area=4.0)
        self.plot = Plot.objects.create(farm=self.farm, name='Nord', area_ha=Decimal('4'))
        self.plot.crops.add(self.mil)
        Activity.objects.create(crop=self.mil, activity_type='Engrais', date=TODAY, cost=Decimal('40000'))
        Sale.objects.create(user=self.user, crop=self.mil, quantity_sold=200, price_per_unit=Decimal('300'), date=TODAY)
        Harvest.objects.create(user=self.user, crop=self.mil, date=TODAY, quantity=1.2, unit='tonnes')

    def test_plot_profitability_and_yield(self):
        data = self.client.get(BASE + 'overview/').data
        plot = data['plots'][0]
        self.assertEqual(plot['revenue'], 60000)
        self.assertEqual(plot['costs'], 40000)
        self.assertEqual(plot['profit'], 20000)
        self.assertEqual(plot['profit_per_ha'], 5000)
        self.assertEqual(plot['harvest'], [{'unit': 'kg', 'quantity': 1200.0, 'yield_per_ha': 300.0}])
        self.assertEqual(data['finance']['current']['net_margin_pct'], 33.3)
        self.assertEqual(data['area_ha'], 4)

    def test_previous_period_comparison(self):
        last_year = TODAY.replace(year=TODAY.year - 1)
        Sale.objects.create(user=self.user, crop=self.mil, quantity_sold=100, price_per_unit=Decimal('300'), date=last_year)
        start = TODAY.replace(month=1, day=1)
        data = self.client.get(f'{BASE}overview/?start={start}&end={TODAY}').data
        self.assertEqual(data['finance']['current']['revenue'], 60000)
        # La période précédente a la même durée et se termine la veille du début
        self.assertEqual(data['period']['previous_end'], (start - datetime.timedelta(days=1)).isoformat())

    def test_a_crop_cannot_belong_to_two_plots(self):
        response = self.client.post(BASE + 'plots/', {'name': 'Sud', 'area_ha': '3', 'crops': [str(self.mil.pk)]},
                                    format='json')
        self.assertEqual(response.status_code, 400)

    def test_daily_worker_without_days_is_not_calculable(self):
        Employee.objects.create(farm=self.farm, full_name='Saisonnier', position='Récolte', contract_type='journalier',
                                pay_basis='daily', pay_rate=Decimal('3000'))
        Employee.objects.create(farm=self.farm, full_name='Chef', position='Chef de culture', contract_type='cdi',
                                pay_rate=Decimal('150000'))
        workforce = self.client.get(BASE + 'overview/').data['workforce']
        self.assertEqual(workforce['headcount'], 2)
        self.assertEqual(workforce['monthly_payroll'], 150000)
        self.assertEqual(workforce['monthly_payroll_unknown_count'], 1)

    def test_upcoming_harvest_and_overdue_maintenance_raise_alerts(self):
        Equipment.objects.create(farm=self.farm, name='Pompe', equipment_type='pompe',
                                 next_maintenance_date=TODAY - datetime.timedelta(days=3))
        data = self.client.get(BASE + 'overview/').data
        kinds = {a['kind'] for a in data['alerts']}
        self.assertIn('maintenance', kinds)
        self.assertIn('harvest', kinds)
        self.assertEqual(data['upcoming_harvests'][0]['name'], 'Mil')

    def test_csv_report(self):
        response = self.client.get(BASE + 'reports/?export=csv&sections=finances,plots')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response['Content-Type'].startswith('text/csv'))
        text = response.content.decode('utf-8')
        self.assertIn('Nord', text)
        self.assertNotIn('STOCK', text)
        self.assertEqual(self.client.get(BASE + 'reports/?sections=inconnue').status_code, 400)


class AIEndpointTests(APITestCase):
    def setUp(self):
        self.user = make_user('khady')
        Farm.objects.create(owner=self.user, name='Ferme')
        self.client.force_authenticate(self.user)

    def test_unavailable_ai_gives_an_honest_message_and_no_answer(self):
        with mock.patch('apps.enterprise.views.llm.generate', return_value=llm.LLMResult(None, llm.UNAVAILABLE)):
            response = self.client.post(BASE + 'ai/', {'question': 'Mon bénéfice ?'}, format='json')
        self.assertEqual(response.status_code, 503)
        self.assertFalse(response.data['available'])
        self.assertNotIn('answer', response.data)

    def test_without_keys_the_real_orchestrator_reports_not_configured(self):
        response = self.client.post(BASE + 'ai/', {'question': 'Mon bénéfice ?'}, format='json')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data['reason'], llm.NOT_CONFIGURED)

    def test_empty_question_is_refused(self):
        self.assertEqual(self.client.post(BASE + 'ai/', {'question': '  '}, format='json').status_code, 400)


class DemoCommandTests(APITestCase):
    def run_command(self):
        from io import StringIO
        from django.core.management import call_command
        call_command('setup_enterprise_demo', stdout=StringIO())

    def test_refused_outside_development(self):
        from django.core.management.base import CommandError
        from django.test import override_settings
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            self.run_command()
        self.assertFalse(Farm.objects.exists())

    def test_creates_a_flagged_demo_farm_and_can_be_rerun_without_duplicates(self):
        from django.test import override_settings
        with override_settings(DEBUG=True):
            self.run_command()
            first = (Plot.objects.count(), Employee.objects.count(), Transaction.objects.count(), Crop.objects.count())
            self.run_command()
        farm = Farm.objects.get()
        self.assertTrue(farm.is_demo)
        self.assertEqual((Plot.objects.count(), Employee.objects.count(), Transaction.objects.count(),
                          Crop.objects.count()), first)
        self.client.force_authenticate(farm.owner)
        data = self.client.get(BASE + 'overview/').data
        self.assertTrue(data['farm']['is_demo'])
        self.assertGreater(data['finance']['current']['revenue'], 0)
        self.assertTrue(any(p['crops'] for p in data['plots']))
        self.assertTrue(data['equipment']['maintenance_overdue'])


class EmptyPlotTests(APITestCase):
    def test_plot_without_crop_is_not_calculable(self):
        user = make_user('seynabou')
        farm = Farm.objects.create(owner=user, name='Ferme')
        Plot.objects.create(farm=farm, name='Jachère', area_ha=Decimal('3'))
        self.client.force_authenticate(user)
        plot = self.client.get(BASE + 'overview/').data['plots'][0]
        self.assertIsNone(plot['profit'])
        self.assertIsNone(plot['profit_per_ha'])


class ScopeFilterTests(APITestCase):
    """Filtrer par parcelle ou par culture ne compte que ce qui lui est rattaché."""

    def setUp(self):
        self.user = make_user('filtre')
        self.client.force_authenticate(self.user)
        self.farm = Farm.objects.create(owner=self.user, name='Ferme')
        self.onion, self.millet = make_crop(self.user, 'Oignon', area=2.0), make_crop(self.user, 'Mil', area=8.0)
        self.north = Plot.objects.create(farm=self.farm, name='Nord', area_ha=Decimal('2'))
        self.south = Plot.objects.create(farm=self.farm, name='Sud', area_ha=Decimal('8'))
        self.north.crops.add(self.onion)
        self.south.crops.add(self.millet)
        for crop, amount in ((self.onion, 1000), (self.millet, 5000)):
            Transaction.objects.create(user=self.user, transaction_type='expense', amount=amount, date=TODAY, crop=crop)
        Transaction.objects.create(user=self.user, transaction_type='expense', amount=700, date=TODAY)

    def expenses(self, query=''):
        return self.client.get(BASE + 'overview/' + query).data['finance']['current']['expenses']

    def test_without_filter_everything_counts(self):
        self.assertEqual(self.expenses(), 6700)

    def test_plot_filter(self):
        data = self.client.get(BASE + f'overview/?plot={self.north.id}').data
        self.assertEqual(data['finance']['current']['expenses'], 1000)
        self.assertEqual([p['name'] for p in data['plots']], ['Nord'])
        self.assertEqual([c['name'] for c in data['crops']], ['Oignon'])
        self.assertEqual(data['area_ha'], 2)
        self.assertEqual(data['filter']['plot']['name'], 'Nord')

    def test_crop_filter(self):
        self.assertEqual(self.expenses(f'?crop={self.millet.id}'), 5000)

    def test_crop_outside_the_chosen_plot_matches_nothing(self):
        self.assertEqual(self.expenses(f'?plot={self.north.id}&crop={self.millet.id}'), 0)

    def test_foreign_or_invalid_identifier_is_refused(self):
        other = make_user('voisin')
        foreign = make_crop(other, 'Riz')
        self.assertEqual(self.client.get(BASE + f'overview/?crop={foreign.id}').status_code, 400)
        self.assertEqual(self.client.get(BASE + 'overview/?plot=abc').status_code, 400)


class PreferenceTests(APITestCase):
    def setUp(self):
        self.client.force_authenticate(make_user('reglages'))

    def test_defaults_then_update(self):
        self.assertEqual(self.client.get(BASE + 'preferences/').data['theme'], 'system')
        response = self.client.patch(BASE + 'preferences/', {'theme': 'dark', 'hidden_alerts': ['harvest']}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get(BASE + 'preferences/').data['hidden_alerts'], ['harvest'])

    def test_bad_avatar_and_unknown_alert_are_refused(self):
        self.assertEqual(self.client.patch(BASE + 'preferences/', {'avatar': 'https://exemple.sn/x.png'},
                                           format='json').status_code, 400)
        self.assertEqual(self.client.patch(BASE + 'preferences/', {'hidden_alerts': ['pirate']},
                                           format='json').status_code, 400)

class PeriodListTests(APITestCase):
    def setUp(self):
        self.user = make_user('periode')
        self.client.force_authenticate(self.user)
        self.farm = Farm.objects.create(owner=self.user, name='Ferme')

    def test_crops_of_another_year_are_not_listed(self):
        make_crop(self.user, 'Actuelle')
        Crop.objects.create(user=self.user, name='Ancienne', crop_type='mil', area_size=1, location='x',
                            planting_date=datetime.date(TODAY.year - 3, 7, 1),
                            expected_harvest_date=datetime.date(TODAY.year - 3, 10, 1), status='harvested')
        names = [c['name'] for c in self.client.get(BASE + 'overview/').data['crops']]
        self.assertEqual(names, ['Actuelle'])

    def test_payroll_can_be_limited_to_a_period(self):
        employee = Employee.objects.create(farm=self.farm, full_name='A', position='Ouvrier', contract_type='cdi',
                                           pay_rate=Decimal('100000'))
        for day in (TODAY, TODAY - datetime.timedelta(days=800)):
            PayrollPayment.objects.create(farm=self.farm, employee=employee, date=day, amount=Decimal('100000'))
        self.assertEqual(len(self.client.get(BASE + 'payroll/').data), 2)
        start = (TODAY - datetime.timedelta(days=30)).isoformat()
        self.assertEqual(len(self.client.get(BASE + f'payroll/?start={start}&end={TODAY.isoformat()}').data), 1)

