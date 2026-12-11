import datetime

from rest_framework.test import APITestCase

from apps.finances.models import Transaction

from .models import Employee, Farm
from .tests import BASE, make_user

TODAY = datetime.date.today()


class ExtrasTests(APITestCase):
    def setUp(self):
        self.user = make_user('+221770008888')
        self.farm = Farm.objects.create(owner=self.user, name='Ferme')
        self.client.force_authenticate(self.user)

    def test_invoice_numbering_payment_and_delete(self):
        data = {'client_name': 'Auchan', 'label': 'Oignons', 'quantity': '100', 'unit_price': '350', 'date': TODAY.isoformat()}
        first = self.client.post(BASE + 'invoices/', data, format='json')
        second = self.client.post(BASE + 'invoices/', data, format='json')
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(first.data['number'], f'F{TODAY.year}-0001')
        self.assertEqual(second.data['number'], f'F{TODAY.year}-0002')
        self.assertFalse(Transaction.objects.filter(user=self.user).exists())
        paid = self.client.post(f"{BASE}invoices/{first.data['id']}/pay/")
        self.assertEqual(paid.status_code, 200)
        self.assertEqual(Transaction.objects.get(user=self.user).amount, 35000)
        self.assertEqual(self.client.post(f"{BASE}invoices/{first.data['id']}/pay/").status_code, 400)
        self.client.delete(f"{BASE}invoices/{first.data['id']}/")
        self.assertFalse(Transaction.objects.filter(user=self.user).exists())

    def test_attendance_computes_daily_pay(self):
        worker = Employee.objects.create(farm=self.farm, full_name='Modou', position='Ouvrier', contract_type='journalier',
                                         pay_basis='daily', pay_rate=3000)
        for days_ago in (0, 1):
            day = (TODAY - datetime.timedelta(days=days_ago)).isoformat()
            self.client.post(BASE + 'attendance/', {'date': day, 'present': [str(worker.id)]}, format='json')
        row = self.client.get(BASE + 'attendance/').data['employees'][0]
        expected = 2 if (TODAY - datetime.timedelta(days=1)).month == TODAY.month else 1
        self.assertEqual(row['days'], expected)
        self.assertEqual(row['due'], 3000 * expected)
        tomorrow = (TODAY + datetime.timedelta(days=1)).isoformat()
        self.assertEqual(self.client.post(BASE + 'attendance/', {'date': tomorrow, 'present': []}, format='json').status_code, 400)

    def test_budget_compares_planned_and_spent(self):
        Transaction.objects.create(user=self.user, transaction_type='expense', amount=120000, date=TODAY,
                                   description='Engrais NPK', category='engrais')
        rows = self.client.post(BASE + 'budget/', {'year': TODAY.year, 'category': 'engrais', 'amount': 100000},
                                format='json').data['rows']
        engrais = next(r for r in rows if r['category'] == 'engrais')
        self.assertEqual(engrais['used_pct'], 120)
        self.assertEqual(self.client.post(BASE + 'budget/', {'category': 'inconnue', 'amount': 1}, format='json').status_code, 400)
