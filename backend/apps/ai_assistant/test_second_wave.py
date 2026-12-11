from django.contrib.auth import get_user_model
from django.test import SimpleTestCase
from rest_framework.test import APITestCase

from apps.finances.models import Transaction
from apps.markets.models import Product

from . import guidance, quick, safety


class MisspeltEmergencyTests(SimpleTestCase):
    def test_emergencies_written_the_way_people_write(self):
        for text, kind in (
            ('enfan a avale produi', 'poisoning'),
            ('ma femme est tombée en pulvérisant', 'poisoning'),
            ('un serpen ma mordu', 'bite'),
            ('mon père ne respire plus', 'accident'),
            ('je me suis coupé avec la machette ça saigne beaucoup', 'accident'),
        ):
            with self.subTest(text=text):
                self.assertEqual(safety.emergency(text), kind)

    def test_farm_talk_is_not_an_emergency(self):
        for text in (
            "mes plants ont bu beaucoup d'eau", 'comment mélanger le produit', "j'ai mangé les oignons de mon champ",
            'les chenilles mangent mes feuilles malgré le produit', "j'ai mis le produit hier", "combien coûte l'engrais",
            'les fruits sont tombés après le traitement', 'comment produire plus de mil',
        ):
            with self.subTest(text=text):
                self.assertIsNone(safety.emergency(text))

    def test_banned_product_with_a_typo(self):
        self.assertTrue(safety.banned_in('furadanne'))


class WhatToPlantTests(APITestCase):
    def test_a_question_naming_no_crop_is_not_answered_with_no_sheet(self):
        for text in ('quelle culture planter maintenant', 'que planter en décembre à Thiès', 'je débute je veux cultiver'):
            with self.subTest(text=text):
                self.assertIsNone(guidance.fixed_answer(text))


class SecondWaveConversationTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='+221771116677', password='x')
        self.client.force_authenticate(self.user)
        Product.objects.create(name='Oignon Local', category='Légumes', current_price=400)
        Product.objects.create(name='Tomate', category='Légumes', current_price=600)

    def ask(self, text, conversation=None):
        body = {'query': text, **({'conversation_id': conversation} if conversation else {})}
        return self.client.post('/api/ai/ask/', body, format='json').data

    def test_corrected_amount_is_the_one_recorded(self):
        first = self.ask('engrais 5000')
        conversation = first['conversation']
        self.assertIn('6 000', self.ask('non en fait 6000', conversation)['response'])
        self.ask('oui', conversation)
        self.assertEqual([float(t.amount) for t in Transaction.objects.filter(user=self.user)], [6000.0])

    def test_price_follow_up_keeps_talking_about_prices(self):
        previous = "Prix de : Oignon Local :\n- Marché Thiès : **588 FCFA le kilo**"
        self.assertIn('Tomate', quick.price_answer('et la tomate ?', self.user, previous=previous)['answer'])
        self.assertIsNone(quick.price_answer('et la tomate ?', self.user, previous='Arrosez le matin.'))

    def test_a_loss_is_not_a_price_question(self):
        self.assertIsNone(quick.price_answer("j'ai perdu 10 kg d'oignon", self.user))
