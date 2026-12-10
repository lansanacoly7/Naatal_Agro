"""
API de l'espace Administration (/api/administration/).

Chaque vue exige IsPlatformAdmin : un exploitant reçoit 403, un visiteur non connecté 401.
"""
from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status, views
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.agriculture.knowledge_review import ProposalError, approve_proposal, reject_proposal
from apps.agriculture.models import KnowledgeProposal

from . import services
from .permissions import IsPlatformAdmin, is_platform_admin

User = get_user_model()
ADMIN_PERMISSIONS = [permissions.IsAuthenticated, IsPlatformAdmin]


def _days(params, default=30, allowed=(7, 30, 90, 365)):
    try:
        value = int(params.get('days', default))
    except (TypeError, ValueError):
        raise ValidationError({'days': 'Nombre de jours invalide.'})
    if value not in allowed:
        raise ValidationError({'days': f"Valeurs possibles : {', '.join(map(str, allowed))}."})
    return value


class AccessView(views.APIView):
    """Permet au site de savoir si le compte connecté a accès à l'administration (200 ou 403)."""
    permission_classes = ADMIN_PERMISSIONS

    def get(self, request):
        return Response({'allowed': True})


class SummaryView(views.APIView):
    permission_classes = ADMIN_PERMISSIONS

    def get(self, request):
        return Response(services.summary(timezone.now()))


class UserListView(views.APIView):
    permission_classes = ADMIN_PERMISSIONS

    def get(self, request):
        now = timezone.now()
        qs = services.users_queryset(request.query_params, now)
        try:
            page = max(1, int(request.query_params.get('page', 1)))
            size = min(100, max(1, int(request.query_params.get('page_size', 25))))
        except ValueError:
            raise ValidationError({'detail': 'Page invalide.'})
        total = qs.count()
        rows = qs[(page - 1) * size: page * size]
        return Response({
            'count': total,
            'page': page,
            'page_size': size,
            'pages': max(1, -(-total // size)),
            'counters': services.user_counters(now),
            'results': [services.user_row(u) for u in rows],
        })


class UserDetailView(views.APIView):
    """PATCH {"is_active": bool} : activer ou désactiver un compte."""
    permission_classes = ADMIN_PERMISSIONS

    def patch(self, request, pk):
        target = get_object_or_404(User.objects.select_related('farm'), pk=pk)
        if set(request.data) - {'is_active'}:
            raise ValidationError({'detail': "Seul l'état actif / désactivé d'un compte se modifie ici."})
        if 'is_active' not in request.data or not isinstance(request.data['is_active'], bool):
            raise ValidationError({'is_active': 'Valeur attendue : true ou false.'})
        if target.pk == request.user.pk:
            raise ValidationError({'detail': 'Vous ne pouvez pas désactiver votre propre compte.'})
        if is_platform_admin(target) or target.is_superuser:
            if not request.user.is_superuser:
                raise PermissionDenied("Seul un superutilisateur peut modifier le compte d'un autre administrateur.")
        active = request.data['is_active']
        with transaction.atomic():
            target.is_active = active
            target.save(update_fields=['is_active'])
            if not active:
                _end_sessions(target)
        target.ai_calls_30d = None  # pas recalculé ici : la liste le donne
        return Response(services.user_row(target))


def _end_sessions(user):
    """Révoque les jetons de rafraîchissement : le compte désactivé ne peut plus prolonger sa session.
    (Les jetons d'accès en cours sont déjà refusés, car SimpleJWT rejette un utilisateur inactif.)"""
    try:
        from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
    except ImportError:  # pragma: no cover - liste noire non installée
        return
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


class AIUsageView(views.APIView):
    permission_classes = ADMIN_PERMISSIONS

    def get(self, request):
        return Response(services.ai_usage(_days(request.query_params), timezone.now()))


class MarketsView(views.APIView):
    permission_classes = ADMIN_PERMISSIONS

    def get(self, request):
        return Response(services.markets_overview())


class PestsView(views.APIView):
    permission_classes = ADMIN_PERMISSIONS

    def get(self, request):
        return Response(services.pests_overview(_days(request.query_params), timezone.now()))


class ProposalListView(views.APIView):
    permission_classes = ADMIN_PERMISSIONS

    def get(self, request):
        state = request.query_params.get('status', 'pending')
        valid = {s for s, _ in KnowledgeProposal.STATUS_CHOICES}
        if state not in valid | {'all'}:
            raise ValidationError({'status': 'Statut inconnu.'})
        qs = KnowledgeProposal.objects.select_related('guide', 'reviewed_by')
        if state != 'all':
            qs = qs.filter(status=state)
        if state == 'pending':
            qs = qs.order_by('created_at')  # la plus ancienne d'abord
        return Response({
            'counts': services.proposal_counts(),
            'results': [services.proposal_row(p) for p in qs[:200]],
        })


class ProposalDecisionView(views.APIView):
    """POST {"note": "…"} sur /approve/ ou /reject/ : réutilise la validation existante des fiches."""
    permission_classes = ADMIN_PERMISSIONS

    def post(self, request, pk, decision):
        proposal = get_object_or_404(KnowledgeProposal.objects.select_related('guide'), pk=pk)
        note = str(request.data.get('note', '')).strip()[:300]
        try:
            if decision == 'approve':
                approve_proposal(proposal, request.user, note)
            else:
                reject_proposal(proposal, request.user, note)
        except ProposalError as error:
            return Response({'detail': str(error)}, status=status.HTTP_400_BAD_REQUEST)
        proposal.refresh_from_db()
        return Response(services.proposal_row(proposal))
