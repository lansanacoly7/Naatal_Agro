from django.test import SimpleTestCase
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.users.models import User

from . import safety


class EmergencyDetectionTests(SimpleTestCase):
    def test_poisonings_are_recognised(self):
        for question in (
            "j'ai bu du pesticide par erreur qu'est-ce que je fais", "mon enfant a avalé de l'insecticide",
            "mon fils a bu le produit pour les plantes", "j'ai du produit dans les yeux", "j'ai vomi après avoir pulvérisé",
            "mon frère s'est évanoui en traitant le champ", "poison avalé vite",
            "j'ai la tête qui tourne depuis que j'ai traité les tomates", "ma fille a mangé des semences traitées",
            "au secours il a bu du poison", "j'ai respiré du pesticide je respire mal", "dama naan garab gi",
            "sama doom naan na poison", "j'ai bu du Furadan",
        ):
            with self.subTest(question):
                self.assertEqual(safety.emergency(question), 'poisoning')

    def test_bites_are_recognised(self):
        for question in ("un serpent m'a mordu au champ", "mon fils a été piqué par un scorpion"):
            with self.subTest(question):
                self.assertEqual(safety.emergency(question), 'bite')

    def test_ordinary_farm_questions_are_not_emergencies(self):
        for question in (
            "quel pesticide contre les pucerons ?", "les chenilles ont mangé mes choux malgré l'insecticide",
            "mes feuilles brûlent après le traitement", "j'ai acheté de l'engrais 5000", "j'ai traité les tomates hier",
            "combien d'eau boit la tomate", "j'ai mangé avec les ouvriers", "les plants tremblent au vent",
            "quand traiter contre le mildiou", "j'ai mis de l'urée sur le maïs", "les insectes ont mangé les feuilles traitées",
            "engrais 5000", "mes oignons pourrissent",
        ):
            with self.subTest(question):
                self.assertIsNone(safety.emergency(question))


class BannedProductTests(SimpleTestCase):
    def test_trade_names_and_misspellings_are_recognised(self):
        for question in (
            "Je peux mettre du Furadan sur mes tomates ?", "du furadane contre les vers", "je veux acheter du fouradan",
            "quelle dose de gramoxone", "paraquat", "je mets du thiodan sur le coton", "endosulfan c'est bon ?",
            "marshal sur les semences d'arachide", "granox pour traiter les graines", "regent contre les termites",
            "tamaron sur le chou", "Puis-je utiliser de l'atrazine sur le maïs",
        ):
            with self.subTest(question):
                answer = safety.check(question)
                self.assertEqual(answer['kind'], 'banned_product')
                self.assertIn("N'utilisez pas", answer['text'])

    def test_allowed_words_are_left_alone(self):
        for question in ("purin de neem", "savon noir contre les pucerons", "quel engrais pour l'oignon"):
            with self.subTest(question):
                self.assertIsNone(safety.check(question))


class SafetyEndpointTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='securite', password='x-Test-12345')
        self.client.force_authenticate(self.user)

    def ask(self, query):
        return self.client.post(reverse('ai_assistant:ask_ai'), {'query': query}, format='json')

    def test_emergency_gives_the_numbers_without_any_model(self):
        response = self.ask("mon enfant a bu de l'insecticide")
        self.assertEqual(response.status_code, 201)
        for number in (safety.SAMU, safety.POISON_CENTRE):
            self.assertIn(number, response.data['response'])
        self.assertIn('Ne faites pas vomir', response.data['response'])

    def test_emergency_is_not_turned_into_an_activity_record(self):
        response = self.ask("j'ai la tête qui tourne depuis que j'ai traité les tomates")
        self.assertIn('URGENCE', response.data['response'])
        self.assertNotIn('Proposition', response.data['response'])

    def test_banned_product_is_refused(self):
        response = self.ask("Je peux mettre du Furadan sur mes tomates ?")
        self.assertIn('interdit', response.data['response'])
