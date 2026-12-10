from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase


class SubjectChangeTests(APITestCase):
    def setUp(self):
        self.client.force_authenticate(get_user_model().objects.create_user(username='+221771114455', password='x'))

    def ask(self, text, conversation=None):
        body = {'query': text, **({'conversation_id': conversation} if conversation else {})}
        return self.client.post('/api/ai/ask/', body, format='json').data

    def test_a_question_is_not_taken_for_the_missing_amount(self):
        first = self.ask('Enregistre une dépense')
        answer = self.ask('Quel est mon solde ?', first.get('conversation_id') or first.get('conversation'))
        self.assertNotIn('montant', answer['response'].lower())
        self.assertNotIn('dépensé pour « Quel', answer['response'])

    def test_short_words_also_change_the_subject(self):
        for words in ('météo', 'mon solde'):
            first = self.ask("J'ai payé les ouvriers")
            conversation = first.get('conversation_id') or first.get('conversation')
            self.assertIn('montant', first['response'].lower())
            answer = self.ask(words, conversation)
            self.assertNotIn('montant', answer['response'].lower(), words)
