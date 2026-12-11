"""API de l'assistant web : conversations, questions, confirmation des actions et documents."""
import datetime
import os

from django.core.exceptions import ValidationError as InvalidValue
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, views
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.agriculture.models import AgronomicGuide

from ..access import TeamPermission
from ..models import AssistantAction, ChatMessage, Conversation, FarmDocument
from ..views import get_farm, parse_period
from . import actions, agent, documents, provider
from .common import ArgError

MAX_QUESTION_CHARS = 2000
MAX_DOCUMENTS = 50
MAX_CONVERSATIONS_LISTED = 60


def action_data(a):
    return {'id': str(a.id), 'kind': a.kind, 'title': a.title, 'details': a.details, 'status': a.status,
            'result': a.result}


def message_data(m):
    return {'id': str(m.id), 'role': m.role, 'content': m.content, 'sources': m.sources, 'charts': m.charts,
            'links': m.links, 'actions': [action_data(a) for a in m.actions.all()],
            'created_at': m.created_at.isoformat()}


def conversation_data(c):
    return {'id': str(c.id), 'title': c.title, 'updated_at': c.updated_at.isoformat()}


def document_data(d):
    return {'id': str(d.id), 'title': d.title, 'kind': d.kind, 'kind_label': d.get_kind_display(),
            'filename': d.filename, 'characters': len(d.text), 'preview': d.text[:240],
            'created_at': d.created_at.isoformat()}


class _AssistantView(views.APIView):
    permission_classes = [TeamPermission]

    def conversations(self, farm):
        return Conversation.objects.filter(farm=farm, user=self.request.user)


class StatusView(_AssistantView):
    def get(self, request):
        farm = get_farm(request.user)
        return Response({'available': provider.configured(), 'guides': AgronomicGuide.objects.count(),
                         'documents': farm.documents.count()})


class ConversationListView(_AssistantView):
    def get(self, request):
        queryset = self.conversations(get_farm(request.user))[:MAX_CONVERSATIONS_LISTED]
        return Response([conversation_data(c) for c in queryset])


class ConversationView(_AssistantView):
    def get(self, request, pk):
        conversation = get_object_or_404(self.conversations(get_farm(request.user)), pk=pk)
        messages = conversation.messages.prefetch_related('actions')
        return Response({**conversation_data(conversation), 'messages': [message_data(m) for m in messages]})

    def delete(self, request, pk):
        get_object_or_404(self.conversations(get_farm(request.user)), pk=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AskView(_AssistantView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'ai_web'

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        question = str(data.get('question', '')).strip()
        if not question:
            raise ValidationError({'question': "Posez une question."})
        if len(question) > MAX_QUESTION_CHARS:
            raise ValidationError({'question': "Question trop longue (2 000 caractères au maximum)."})
        farm = get_farm(request.user)
        start, end = parse_period(data)
        conversation, history = None, []
        if data.get('conversation'):
            try:
                conversation = self.conversations(farm).filter(pk=data['conversation']).first()
            except (ValueError, TypeError, InvalidValue):
                conversation = None
            if conversation is None:
                return Response({'detail': "Conversation introuvable."}, status=status.HTTP_404_NOT_FOUND)
            history = list(conversation.messages.prefetch_related('actions'))

        try:
            reply = agent.answer(farm, question, history, start, end, datetime.date.today())
        except agent.Unavailable as exc:
            # Rien n'est enregistré : la question reste dans la zone de saisie, prête à être renvoyée
            return Response({'reason': exc.reason, 'detail': exc.message}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        with transaction.atomic():
            if conversation is None:
                title = ' '.join(question.split())
                conversation = Conversation.objects.create(
                    farm=farm, user=request.user, title=title if len(title) <= 70 else title[:69].rstrip() + '…')
            else:
                conversation.save(update_fields=['updated_at'])
            position = conversation.messages.count()
            asked = ChatMessage.objects.create(conversation=conversation, role='user', content=question, position=position)
            answered = ChatMessage.objects.create(
                conversation=conversation, role='assistant', content=reply['text'], sources=reply['sources'],
                charts=reply['charts'], links=reply['links'], position=position + 1)
            for prepared in reply['actions']:
                AssistantAction.objects.create(message=answered, kind=prepared.kind, params=prepared.params,
                                               title=prepared.title, details=prepared.details)
        return Response({'conversation': conversation_data(conversation),
                         'messages': [message_data(asked), message_data(answered)]})


class ActionView(_AssistantView):
    """``confirm`` exécute l'action proposée, ``cancel`` l'abandonne. Une action ne se décide qu'une fois."""

    def post(self, request, pk, decision):
        farm = get_farm(request.user)
        with transaction.atomic():
            proposal = get_object_or_404(
                AssistantAction.objects.select_for_update().filter(
                    message__conversation__farm=farm, message__conversation__user=request.user), pk=pk)
            if proposal.status != 'pending':
                return Response({'detail': "Cette action a déjà été traitée.", 'action': action_data(proposal)},
                                status=status.HTTP_409_CONFLICT)
            if decision == 'confirm':
                try:
                    proposal.result = actions.execute(farm, proposal.kind, proposal.params)[:255]
                except ArgError as exc:
                    return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
                proposal.status = 'done'
            else:
                proposal.status = 'cancelled'
            proposal.decided_at = timezone.now()
            proposal.save(update_fields=['status', 'result', 'decided_at'])
        return Response(action_data(proposal))


class DocumentListView(_AssistantView):
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'ai_web'

    def get_throttles(self):
        return super().get_throttles() if self.request.method == 'POST' else []

    def get(self, request):
        return Response([document_data(d) for d in get_farm(request.user).documents.all()])

    def post(self, request):
        farm = get_farm(request.user)
        uploaded = request.FILES.get('file')
        if uploaded is None:
            raise ValidationError({'detail': "Choisissez un fichier."})
        if farm.documents.count() >= MAX_DOCUMENTS:
            raise ValidationError({'detail': f"Limite de {MAX_DOCUMENTS} documents atteinte : supprimez-en un."})
        kind = request.data.get('kind') or 'autre'
        if kind not in dict(FarmDocument.KIND_CHOICES):
            raise ValidationError({'detail': "Type de document inconnu."})
        try:
            text = documents.extract_text(uploaded)
        except documents.DocumentError as exc:
            raise ValidationError({'detail': str(exc)})
        filename = os.path.basename(uploaded.name)[:200]
        title = str(request.data.get('title') or '').strip() or os.path.splitext(filename)[0]
        document = FarmDocument.objects.create(farm=farm, title=title[:160], kind=kind, filename=filename, text=text)
        return Response(document_data(document), status=status.HTTP_201_CREATED)


class DocumentView(_AssistantView):
    def delete(self, request, pk):
        get_object_or_404(get_farm(request.user).documents, pk=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
