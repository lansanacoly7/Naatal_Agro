from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .models import Crop


class ParcelPositionTests(APITestCase):
    def setUp(self):
        users = get_user_model().objects
        self.ali = users.create_user(username='+221771110001', password='x')
        self.crop = Crop.objects.create(
            user=self.ali, name='Parcelle Poivron', crop_type='Poivron', planting_date='2026-10-01',
            expected_harvest_date='2027-01-15', area_size=1, location='Diamniadio')
        self.client.force_authenticate(self.ali)
        self.url = f'/api/agriculture/crops/{self.crop.id}/'

    def test_the_position_of_a_field_is_saved(self):
        response = self.client.patch(self.url, {'latitude': 14.72, 'longitude': -17.18}, format='json')
        self.assertEqual(response.status_code, 200)
        self.crop.refresh_from_db()
        self.assertEqual((self.crop.latitude, self.crop.longitude), (14.72, -17.18))

    def test_a_position_outside_senegal_is_refused(self):
        for body in ({'latitude': 48.85, 'longitude': 2.35}, {'latitude': 14.72}):
            self.assertEqual(self.client.patch(self.url, body, format='json').status_code, 400, body)

    def test_route_goes_to_the_saved_position(self):
        self.crop.latitude, self.crop.longitude = 14.72, -17.18
        self.crop.save()
        with patch('apps.agriculture.views.route_to_market', return_value={'straight_km': 3.0, 'car': None, 'foot': None}) as route:
            response = self.client.get(self.url + 'route/', {'lat': 14.70, 'lon': -17.20, 'to_lat': 15, 'to_lon': -16})
        self.assertEqual(response.data['destination'], {'lat': 14.72, 'lon': -17.18})
        route.assert_called_once_with((14.70, -17.20), (14.72, -17.18))

    def test_route_to_someone_elses_field_is_refused(self):
        self.client.force_authenticate(get_user_model().objects.create_user(username='+221771110002', password='x'))
        self.assertEqual(self.client.get(self.url + 'route/', {'lat': 14.7, 'lon': -17.2}).status_code, 404)
