from unittest.mock import patch

from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from apps.markets.models import Product
from apps.users.models import User

from . import guidance, quick
from .services import DOSE_REMOVED_NOTICE, drop_unsupported_doses


class UnsupportedDoseTests(SimpleTestCase):
    SHEET = "NPK 10-10-20 : 150 kg par hectare, puis 1 657 kg de grains. Fumier : 1 à 3 t/ha. 25 g par m². [1]"

    def test_a_dose_missing_from_the_sheet_is_removed(self):
        answer = "Observez vos plants [1].\n- Savon noir : 5 ml par litre d'eau."
        cleaned = drop_unsupported_doses(answer, self.SHEET)
        self.assertNotIn('5 ml', cleaned)
        self.assertIn('Observez vos plants', cleaned)
        self.assertIn(DOSE_REMOVED_NOTICE, cleaned)

    def test_doses_from_the_sheet_are_kept(self):
        answer = "- 150 kg par hectare [1]\n- 25 grammes par m² [1]\n- jusqu'à 3 t/ha [1]\n- 1657 kg [1]"
        self.assertEqual(drop_unsupported_doses(answer, self.SHEET), answer)


class FixedAnswerTests(TestCase):
    def assert_contains(self, question, expected, **kwargs):
        answer = guidance.fixed_answer(question, **kwargs)
        self.assertIsNotNone(answer, question)
        self.assertIn(expected, answer['answer'], question)

    def test_livestock_is_not_improvised(self):
        for question in ("comment élever des poulets ?", "ma chèvre est malade, quel médicament je lui donne ?",
                         "quel vaccin pour les moutons", "mes poules meurent"):
            self.assert_contains(question, 'vétérinaire')

    def test_a_crop_without_sheet_gets_no_invented_advice(self):
        for question in ("comment cultiver le quinoa violet ?", "comment planter des fraises", "dose d'engrais pour le blé"):
            self.assert_contains(question, 'pas de fiche vérifiée')

    def test_a_symptom_asks_for_a_photo(self):
        for question in ("tomate pas bon", "mes plants meurent", "taches blanches sur les feuilles"):
            self.assert_contains(question, 'photo')

    def test_wolof_is_announced_as_not_reliable_yet(self):
        self.assert_contains("sama tamaate dafa feebar", 'wolof', is_wolof=True)

    @override_settings(AI_WOLOF_GENERATION=True)
    def test_wolof_generation_can_be_switched_back_on(self):
        self.assertIsNone(guidance.fixed_answer("Quel engrais pour l'oignon ?", is_wolof=True))

    def test_ordinary_crop_questions_still_reach_the_sheets(self):
        for question in ("Quel engrais pour l'oignon ?", "quand semer le mil", "j'ai des chenilles sur le mil, je mets quoi ?",
                         "fumier de poulet pour mes tomates", "oui"):
            self.assertIsNone(guidance.fixed_answer(question), question)


class QuickUnderstandingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='compris', password='x-Test-12345', location='Thiès, Sénégal')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        Product.objects.create(name='Oignon Local', category='Légumes', current_price=400)

    def test_adding_a_crop_needs_no_model(self):
        self.assertEqual(quick.farm_task(self.user, 'ajoute une culture de mil'), ('create_crop', {'name': 'Mil'}))
        with patch('apps.ai_assistant.llm.generate') as model:
            response = self.client.post('/api/ai/ask/', {'query': 'ajoute une culture de mil'}, format='json')
        model.assert_not_called()
        self.assertIn('hectares', response.data['response'])

    def test_price_questions_are_answered_without_a_model(self):
        for question in ("prix", "prix de l'oignon", "l'oignon c'est combien", "à combien se vend l'oignon ?"):
            self.assertIsNotNone(quick.price_answer(question, self.user), question)

    def test_questions_about_own_records_are_not_price_questions(self):
        for question in ("combien d'oignon il me reste ?", "j'ai vendu mon oignon à quel prix", "mes ventes"):
            self.assertIsNone(quick.price_answer(question, self.user), question)


class PhotoAnswerTests(SimpleTestCase):
    def test_suggestions_in_bold_never_stay_in_the_answer(self):
        from .services import split_suggestions
        for line in ('SUGGESTIONS: a | b', '**SUGGESTIONS:** a | b', '**Suggestions** : a | b'):
            answer, suggestions = split_suggestions(f"Cela peut être une maladie.\n{line}")
            self.assertEqual(answer, 'Cela peut être une maladie.', line)
            self.assertEqual(suggestions, ['a', 'b'], line)

    def test_a_photo_answer_carries_the_warning_and_no_dose(self):
        from .services import PHOTO_NOTICE, answer_question
        reply = "Je vois des taches brunes.\nMettez 20 g de produit par litre."
        with patch('apps.ai_assistant.services.call_llm', return_value=reply):
            answer = answer_question("C'est quoi ?", image_base64='AAAA')['answer']
        self.assertIn(PHOTO_NOTICE, answer)
        self.assertNotIn('20 g', answer)
