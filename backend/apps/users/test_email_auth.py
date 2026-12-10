"""Connexion et inscription par adresse e-mail (en plus du numéro de téléphone)."""
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

User = get_user_model()
REGISTER = '/api/users/auth/register/'
LOGIN = '/api/users/auth/login/'
PASSWORD = 'Recolte-Mil-2026!'


class EmailRegistrationTests(APITestCase):
    def register(self, **data):
        return self.client.post(REGISTER, {'full_name': 'Awa Ndiaye', 'password': PASSWORD, **data}, format='json')

    def test_register_and_login_with_email_only(self):
        self.assertEqual(self.register(email='Awa@Domaine.sn').status_code, 201)
        user = User.objects.get(email='awa@domaine.sn')
        self.assertEqual(user.username, 'awa@domaine.sn')
        self.assertIsNone(user.phone)
        response = self.client.post(LOGIN, {'email': 'AWA@domaine.sn', 'password': PASSWORD}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertIn('access', response.data)

    def test_phone_account_can_also_log_in_with_its_email(self):
        self.assertEqual(self.register(phone_number='+221771112233', email='awa@domaine.sn').status_code, 201)
        by_email = self.client.post(LOGIN, {'email': 'awa@domaine.sn', 'password': PASSWORD}, format='json')
        by_phone = self.client.post(LOGIN, {'phone_number': '+221771112233', 'password': PASSWORD}, format='json')
        self.assertEqual((by_email.status_code, by_phone.status_code), (200, 200))

    def test_phone_or_email_is_required(self):
        response = self.register()
        self.assertEqual(response.status_code, 400)
        self.assertIn('phone_number', response.data)

    def test_the_same_email_cannot_be_used_twice(self):
        self.register(email='awa@domaine.sn')
        response = self.register(email='AWA@domaine.sn', phone_number='+221774445566')
        self.assertEqual(response.status_code, 400)
        self.assertIn('email', response.data)

    def test_wrong_password_with_email_is_refused(self):
        self.register(email='awa@domaine.sn')
        response = self.client.post(LOGIN, {'email': 'awa@domaine.sn', 'password': 'faux'}, format='json')
        self.assertEqual(response.status_code, 401)

    def test_an_email_shared_by_two_old_accounts_never_picks_one(self):
        User.objects.create_user(username='+221770000001', password=PASSWORD, email='double@domaine.sn')
        User.objects.create_user(username='+221770000002', password=PASSWORD, email='double@domaine.sn')
        response = self.client.post(LOGIN, {'email': 'double@domaine.sn', 'password': PASSWORD}, format='json')
        self.assertEqual(response.status_code, 401)


class ProfileEmailTests(APITestCase):
    def test_changing_email_moves_the_login_identifier(self):
        user = User.objects.create_user(username='old@domaine.sn', email='old@domaine.sn', password=PASSWORD)
        self.client.force_authenticate(user)
        self.assertEqual(self.client.patch('/api/users/me/', {'email': 'new@domaine.sn'}, format='json').status_code, 200)
        self.client.force_authenticate(None)
        response = self.client.post(LOGIN, {'email': 'new@domaine.sn', 'password': PASSWORD}, format='json')
        self.assertEqual(response.status_code, 200)

    def test_cannot_take_someone_else_email_nor_remove_the_only_identifier(self):
        User.objects.create_user(username='a@domaine.sn', email='a@domaine.sn', password=PASSWORD)
        user = User.objects.create_user(username='b@domaine.sn', email='b@domaine.sn', password=PASSWORD)
        self.client.force_authenticate(user)
        self.assertEqual(self.client.patch('/api/users/me/', {'email': 'a@domaine.sn'}, format='json').status_code, 400)
        self.assertEqual(self.client.patch('/api/users/me/', {'email': ''}, format='json').status_code, 400)
