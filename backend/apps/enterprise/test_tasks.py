import datetime

from rest_framework.test import APITestCase

from .models import Farm
from .tests import BASE, make_user


class TaskTests(APITestCase):
    def setUp(self):
        self.user = make_user('+221770003333')
        self.farm = Farm.objects.create(owner=self.user, name='Ferme')
        self.client.force_authenticate(self.user)

    def test_late_task_raises_alert_until_done(self):
        yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
        created = self.client.post(BASE + 'tasks/', {'title': 'Irriguer', 'due_date': yesterday}, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        kinds = [a['kind'] for a in self.client.get(BASE + 'overview/').data['alerts']]
        self.assertIn('task', kinds)
        self.client.patch(f"{BASE}tasks/{created.data['id']}/", {'status': 'done'}, format='json')
        kinds = [a['kind'] for a in self.client.get(BASE + 'overview/').data['alerts']]
        self.assertNotIn('task', kinds)

    def test_other_farm_sees_nothing(self):
        self.client.post(BASE + 'tasks/', {'title': 'Semer', 'due_date': '2026-12-20'}, format='json')
        other = make_user('+221770004444')
        Farm.objects.create(owner=other, name='Autre')
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(BASE + 'tasks/').data, [])
