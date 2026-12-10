import json

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.agriculture.models import AgronomicGuide, KnowledgeProposal, PestReport
from apps.ai_assistant.models import LLMUsage
from apps.enterprise.models import Farm
from apps.markets.models import Market, Price

User = get_user_model()
BASE = '/api/administration/'
GOOD_URL = 'https://agriculture.gouv.sn/wp-content/uploads/2024/01/guide-test.pdf'

GET_ROUTES = ['access/', 'summary/', 'users/', 'ai-usage/', 'markets/', 'pests/', 'proposals/']


def make_user(username, **extra):
    return User.objects.create_user(username=username, password='Motdepasse123!', **extra)


class AccessControlTests(APITestCase):
    """L'accès est vérifié par le serveur, sur chaque route."""

    def setUp(self):
        self.farmer = make_user('exploitant', role='farmer')
        self.target = make_user('cible')

    def test_anonymous_gets_401_everywhere(self):
        for route in GET_ROUTES:
            with self.subTest(route=route):
                self.assertEqual(self.client.get(BASE + route).status_code, 401)

    def test_farmer_gets_403_on_every_route(self):
        self.client.force_authenticate(self.farmer)
        for route in GET_ROUTES:
            with self.subTest(route=route):
                self.assertEqual(self.client.get(BASE + route).status_code, 403)
        self.assertEqual(self.client.patch(f'{BASE}users/{self.target.pk}/', {'is_active': False}, format='json').status_code, 403)
        self.target.refresh_from_db()
        self.assertTrue(self.target.is_active)

    def test_farmer_cannot_approve_a_proposal(self):
        proposal = KnowledgeProposal.objects.create(
            guide=AgronomicGuide.objects.get(slug='mil'), field='harvest', proposed_text='Texte', quote='Extrait',
            source_title='Guide', source_publisher='Ministère', source_url=GOOD_URL)
        self.client.force_authenticate(self.farmer)
        self.assertEqual(self.client.post(f'{BASE}proposals/{proposal.pk}/approve/').status_code, 403)
        proposal.refresh_from_db()
        self.assertEqual(proposal.status, 'pending')

    def test_staff_and_admin_role_are_allowed(self):
        for user in (make_user('equipe', is_staff=True), make_user('gestion', role='admin')):
            self.client.force_authenticate(user)
            for route in GET_ROUTES:
                with self.subTest(user=user.username, route=route):
                    self.assertEqual(self.client.get(BASE + route).status_code, 200)

    def test_deactivated_admin_loses_access(self):
        admin = make_user('ancien', role='admin', is_active=False)
        self.client.force_authenticate(admin)
        self.assertEqual(self.client.get(BASE + 'summary/').status_code, 403)

    def test_profile_exposes_the_flag_without_changing_other_fields(self):
        self.client.force_authenticate(self.farmer)
        body = self.client.get('/api/users/me/').json()
        self.assertIs(body['is_platform_admin'], False)
        self.assertEqual(body['role'], 'farmer')
        self.client.force_authenticate(make_user('chef', is_staff=True))
        self.assertIs(self.client.get('/api/users/me/').json()['is_platform_admin'], True)

    def test_flag_cannot_be_set_through_the_profile(self):
        self.client.force_authenticate(self.farmer)
        self.client.patch('/api/users/me/', {'is_platform_admin': True, 'role': 'admin'}, format='json')
        self.farmer.refresh_from_db()
        self.assertEqual(self.farmer.role, 'farmer')
        self.assertEqual(self.client.get(BASE + 'summary/').status_code, 403)


class UserManagementTests(APITestCase):
    def setUp(self):
        self.admin = make_user('gestion', role='admin')
        self.client.force_authenticate(self.admin)

    def test_search_and_filters(self):
        awa = make_user('awa', first_name='Awa', last_name='Ndiaye', phone='+221771112233')
        Farm.objects.create(owner=awa, name='Ferme du Littoral')
        make_user('moussa', first_name='Moussa', is_active=False)
        body = self.client.get(BASE + 'users/', {'search': 'littoral'}).json()
        self.assertEqual([r['username'] for r in body['results']], ['awa'])
        self.assertEqual(body['results'][0]['farm']['name'], 'Ferme du Littoral')
        self.assertEqual([r['username'] for r in self.client.get(BASE + 'users/', {'status': 'inactive'}).json()['results']], ['moussa'])
        self.assertEqual([r['username'] for r in self.client.get(BASE + 'users/', {'role': 'admin'}).json()['results']], ['gestion'])
        self.assertEqual(self.client.get(BASE + 'users/', {'search': '1112233'}).json()['count'], 1)

    def test_pagination(self):
        for i in range(30):
            make_user(f'membre{i}')
        body = self.client.get(BASE + 'users/', {'page_size': 25, 'page': 2}).json()
        self.assertEqual(body['count'], 31)
        self.assertEqual(body['pages'], 2)
        self.assertEqual(len(body['results']), 6)

    def test_deactivate_and_reactivate_a_farmer(self):
        farmer = make_user('awa')
        refresh = RefreshToken.for_user(farmer)
        response = self.client.patch(f'{BASE}users/{farmer.pk}/', {'is_active': False}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertIs(response.json()['is_active'], False)
        farmer.refresh_from_db()
        self.assertFalse(farmer.is_active)
        # ses sessions ne peuvent plus être prolongées
        self.assertTrue(BlacklistedToken.objects.filter(token__jti=refresh['jti']).exists())
        self.assertEqual(self.client.post('/api/users/auth/refresh/', {'refresh': str(refresh)}, format='json').status_code, 401)
        self.client.patch(f'{BASE}users/{farmer.pk}/', {'is_active': True}, format='json')
        farmer.refresh_from_db()
        self.assertTrue(farmer.is_active)

    def test_cannot_deactivate_yourself(self):
        response = self.client.patch(f'{BASE}users/{self.admin.pk}/', {'is_active': False}, format='json')
        self.assertEqual(response.status_code, 400)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_only_a_superuser_can_deactivate_another_admin(self):
        other = make_user('equipe', is_staff=True)
        self.assertEqual(self.client.patch(f'{BASE}users/{other.pk}/', {'is_active': False}, format='json').status_code, 403)
        self.client.force_authenticate(User.objects.create_superuser('racine', password='Motdepasse123!'))
        self.assertEqual(self.client.patch(f'{BASE}users/{other.pk}/', {'is_active': False}, format='json').status_code, 200)

    def test_only_is_active_can_be_changed(self):
        farmer = make_user('awa')
        response = self.client.patch(f'{BASE}users/{farmer.pk}/', {'role': 'admin'}, format='json')
        self.assertEqual(response.status_code, 400)
        farmer.refresh_from_db()
        self.assertEqual(farmer.role, 'farmer')
        self.assertEqual(self.client.patch(f'{BASE}users/{farmer.pk}/', {'is_active': 'non'}, format='json').status_code, 400)


class IndicatorTests(APITestCase):
    def setUp(self):
        self.client.force_authenticate(make_user('gestion', role='admin'))

    def test_ai_usage_counts_without_any_conversation_text(self):
        awa = make_user('awa', first_name='Awa')
        LLMUsage.objects.create(user=awa, provider='groq', model='m', feature='chat', ok=True, latency_ms=800,
                                prompt_chars=1234, completion_chars=567)
        LLMUsage.objects.create(user=awa, provider='groq', model='m', feature='chat', ok=False, error_kind='timeout')
        body = self.client.get(BASE + 'ai-usage/', {'days': 7}).json()
        self.assertEqual((body['calls'], body['ok'], body['failed'], body['success_pct']), (2, 1, 1, 50.0))
        self.assertEqual(body['avg_latency_ms'], 800)
        self.assertEqual(body['top_users'][0]['name'], 'Awa')
        self.assertEqual(body['errors'], [{'kind': 'timeout', 'count': 1}])
        raw = json.dumps(body)
        for forbidden in ('prompt_chars', 'completion_chars', 'prompt', 'answer', 'message'):
            self.assertNotIn(f'"{forbidden}"', raw)

    def test_empty_platform_gives_not_computable_not_zero(self):
        ai = self.client.get(BASE + 'ai-usage/').json()
        self.assertEqual(ai['calls'], 0)
        self.assertIsNone(ai['success_pct'])
        self.assertIsNone(ai['avg_latency_ms'])
        markets = self.client.get(BASE + 'markets/').json()
        self.assertIsNone(markets['wfp_pct'])
        self.assertIsNone(markets['last_wfp_date'])

    def test_invalid_days_is_refused(self):
        self.assertEqual(self.client.get(BASE + 'ai-usage/', {'days': 'abc'}).status_code, 400)
        self.assertEqual(self.client.get(BASE + 'pests/', {'days': 1000}).status_code, 400)

    def test_market_sources_share_and_last_official_reading(self):
        market = Market.objects.create(name='Marché test', region='Thiès')
        today = timezone.now().date()
        Price.objects.create(market=market, product_name='Oignon', price=400, date=today, source='wfp')
        Price.objects.create(market=market, product_name='Oignon', price=410, date=today, source='generated')
        Price.objects.create(market=market, product_name='Mil', price=300, date=today, source='generated')
        body = self.client.get(BASE + 'markets/').json()
        row = next(m for m in body['markets'] if m['name'] == 'Marché test')
        self.assertEqual((row['prices'], row['wfp'], row['generated'], row['wfp_pct']), (3, 1, 2, 33.3))
        self.assertEqual(row['last_wfp_date'], today.isoformat())

    def test_pest_groups_flag_alerts_with_the_model_threshold(self):
        reporter = make_user('awa')
        for _ in range(10):
            PestReport.objects.create(user=reporter, pest_name='Chenille légionnaire', location='Thiès')
        PestReport.objects.create(user=reporter, pest_name='chenille légionnaire', location='thiès')
        PestReport.objects.create(user=reporter, pest_name='Criquet', location='Kaolack')
        body = self.client.get(BASE + 'pests/').json()
        self.assertEqual(body['reports'], 12)
        self.assertEqual(body['alerts_count'], 1)
        first = body['groups'][0]
        self.assertEqual((first['count'], first['alert']), (11, True))  # casse ignorée
        self.assertEqual(body['alert_rule'], {'threshold': 10, 'window_days': 7})


class ProposalReviewTests(APITestCase):
    def setUp(self):
        self.reviewer = make_user('relecteur', is_staff=True)
        self.client.force_authenticate(self.reviewer)
        self.guide = AgronomicGuide.objects.get(slug='mil')

    def make(self, **overrides):
        data = dict(guide=self.guide, field='harvest', proposed_text="Récolter quand l'épi est sec.",
                    quote='Les épis sont récoltés à maturité complète.', source_title='Guide test',
                    source_publisher='Ministère', source_year='2024', source_url=GOOD_URL)
        data.update(overrides)
        return KnowledgeProposal.objects.create(**data)

    def test_list_pending_then_approve_adds_text_to_the_guide(self):
        proposal = self.make()
        body = self.client.get(BASE + 'proposals/').json()
        self.assertEqual(body['counts']['pending'], 1)
        self.assertTrue(body['results'][0]['source']['trusted'])
        response = self.client.post(f'{BASE}proposals/{proposal.pk}/approve/', {'note': 'vérifié'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'approved')
        self.assertEqual(response.json()['reviewed_by'], 'relecteur')
        self.guide.refresh_from_db()
        self.assertIn("Récolter quand l'épi est sec.", self.guide.harvest)

    def test_untrusted_source_cannot_be_approved(self):
        proposal = self.make(source_url='https://exemple.com/x.pdf')
        response = self.client.post(f'{BASE}proposals/{proposal.pk}/approve/')
        self.assertEqual(response.status_code, 400)
        self.assertIn('confiance', response.json()['detail'])
        proposal.refresh_from_db()
        self.assertEqual(proposal.status, 'pending')

    def test_reject_and_double_decision(self):
        proposal = self.make()
        self.assertEqual(self.client.post(f'{BASE}proposals/{proposal.pk}/reject/', {'note': 'hors sujet'}, format='json').status_code, 200)
        self.assertEqual(self.client.post(f'{BASE}proposals/{proposal.pk}/approve/').status_code, 400)
        self.assertEqual(self.client.get(BASE + 'proposals/', {'status': 'rejected'}).json()['results'][0]['review_note'], 'hors sujet')
