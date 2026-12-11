from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .models import Farm
from .tests import BASE, make_user


class TeamTests(APITestCase):
    def setUp(self):
        self.owner = make_user('+221770005555')
        Farm.objects.create(owner=self.owner, name='Ferme')
        self.client.force_authenticate(self.owner)

    def add(self, role, phone):
        response = self.client.post(BASE + 'team/', {
            'full_name': 'Awa', 'role': role, 'identifier': phone, 'password': 'MotDePasse2026#'}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        return get_user_model().objects.get(phone=phone)

    def test_accountant_writes_money_for_the_farm_but_not_plots_or_team(self):
        member = self.add('comptable', '+221770006666')
        self.client.force_authenticate(member)
        self.assertEqual(self.client.get(BASE + 'farm/').data['name'], 'Ferme')
        spent = self.client.post(BASE + 'transactions/', {
            'transaction_type': 'expense', 'amount': '5000', 'date': '2026-12-01', 'description': 'Gasoil'}, format='json')
        self.assertEqual(spent.status_code, 201, spent.data)
        self.assertEqual(self.owner.transactions.count(), 1)
        self.assertEqual(self.client.post(BASE + 'plots/', {'name': 'P', 'area_ha': 1}, format='json').status_code, 403)
        self.assertEqual(self.client.get(BASE + 'team/').status_code, 403)

    def test_crop_chief_does_not_see_payroll(self):
        self.client.force_authenticate(self.add('chef_culture', '+221770007777'))
        self.assertEqual(self.client.get(BASE + 'payroll/').status_code, 403)
        self.assertEqual(self.client.get(BASE + 'transactions/').status_code, 403)
        self.assertEqual(self.client.post(BASE + 'plots/', {'name': 'P', 'area_ha': 1}, format='json').status_code, 201)
