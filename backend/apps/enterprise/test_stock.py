import datetime

from rest_framework.test import APITestCase

from apps.finances.models import Transaction
from apps.inventory.models import StockItem

from .models import Farm
from .tests import BASE, make_user

TODAY = datetime.date.today().isoformat()


class PurchaseTests(APITestCase):
    def setUp(self):
        self.user = make_user('+221770001111')
        self.farm = Farm.objects.create(owner=self.user, name='Ferme')
        self.client.force_authenticate(self.user)

    def buy(self, **extra):
        data = {'item_name': 'Urée', 'quantity': 10, 'unit': 'sacs', 'amount': '180000', 'date': TODAY, **extra}
        return self.client.post(BASE + 'purchases/', data, format='json')

    def test_purchase_adds_stock_and_expense_then_delete_reverses_both(self):
        first = self.buy()
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(self.buy().status_code, 201)
        item = StockItem.objects.get(user=self.user, name='Urée')
        self.assertEqual(item.quantity, 20)
        self.assertEqual(Transaction.objects.filter(user=self.user, category='engrais').count(), 2)
        self.client.delete(f"{BASE}purchases/{first.data['id']}/")
        item.refresh_from_db()
        self.assertEqual(item.quantity, 10)
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 1)

    def test_threshold_and_use(self):
        self.buy()
        item = StockItem.objects.get(user=self.user)
        url = f'{BASE}stock/{item.id}/'
        self.assertTrue(self.client.patch(url, {'min_quantity': 15}, format='json').data['alert'])
        self.assertEqual(self.client.patch(url, {'use': 4}, format='json').data['quantity'], 6)
        self.assertEqual(self.client.patch(url, {'use': 50}, format='json').status_code, 400)

    def test_other_farm_cannot_see_or_use(self):
        self.buy()
        item = StockItem.objects.get(user=self.user)
        other = make_user('+221770002222')
        Farm.objects.create(owner=other, name='Autre')
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(BASE + 'purchases/').data, [])
        self.assertEqual(self.client.patch(f'{BASE}stock/{item.id}/', {'use': 1}, format='json').status_code, 404)
