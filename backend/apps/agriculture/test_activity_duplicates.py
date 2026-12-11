import datetime

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from apps.finances.models import Transaction

from .models import Activity, Crop


class ActivityDuplicateTests(APITestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username='+221771112233', password='x')
        today = datetime.date.today()
        self.crop = Crop.objects.create(user=user, name='Tomate', crop_type='Légume', area_size=1, location='Thiès', planting_date=today,
                                        expected_harvest_date=today + datetime.timedelta(days=90))
        self.client.force_authenticate(user)
        self.payload = {'crop': str(self.crop.pk), 'activity_type': 'Engrais', 'description': 'Urée',
                        'date': today.isoformat(), 'cost': 5000}

    def test_the_same_activity_sent_twice_is_recorded_once(self):
        first = self.client.post('/api/agriculture/activities/', self.payload, format='json')
        again = self.client.post('/api/agriculture/activities/', self.payload, format='json')
        self.assertEqual((first.status_code, again.status_code), (201, 200))
        self.assertEqual(again.data['id'], first.data['id'])
        self.assertEqual(Activity.objects.count(), 1)
        self.assertEqual(Transaction.objects.count(), 1)

    def test_a_different_activity_is_still_recorded(self):
        self.client.post('/api/agriculture/activities/', self.payload, format='json')
        other = self.client.post('/api/agriculture/activities/', {**self.payload, 'activity_type': 'Arrosage'}, format='json')
        self.assertEqual(other.status_code, 201)
        self.assertEqual(Activity.objects.count(), 2)
