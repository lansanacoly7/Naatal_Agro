"""
Indicateurs de l'espace Administration.

Règles : aucune valeur inventée (``None`` = « non calculable ») ; l'usage de l'IA ne contient jamais le texte
des conversations (le journal ``LLMUsage`` n'en stocke que la longueur, et on ne l'expose même pas).
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Avg, Count, Max, Min, Q, Sum
from django.db.models.functions import Lower, TruncDate
from django.utils import timezone

from apps.agriculture.knowledge_review import is_trusted_url
from apps.agriculture.models import KnowledgeProposal, PestReport
from apps.ai_assistant.models import LLMUsage
from apps.markets.models import Market, Price

User = get_user_model()

# Seuil d'alerte appliqué par PestReport.save() : 10 signalements du même ravageur au même endroit en 7 jours
PEST_ALERT_THRESHOLD = 10
PEST_ALERT_WINDOW_DAYS = 7
FEATURE_LABELS = dict(LLMUsage.FEATURE_CHOICES)


def pct(part, total):
    return None if not total else round(part / total * 100, 1)


def display_name(user):
    if user is None:
        return None
    name = f'{user.first_name} {user.last_name}'.strip()
    return name or user.username


# ---------------------------------------------------------------------------------------------------------------
# Utilisateurs
# ---------------------------------------------------------------------------------------------------------------
def user_counters(now):
    since = now - timedelta(days=30)
    admin_q = Q(is_staff=True) | Q(is_superuser=True) | Q(role='admin')
    return User.objects.aggregate(
        total=Count('id'),
        active=Count('id', filter=Q(is_active=True)),
        inactive=Count('id', filter=Q(is_active=False)),
        admins=Count('id', filter=admin_q),
        new_30d=Count('id', filter=Q(date_joined__gte=since)),
        with_farm=Count('id', filter=Q(farm__isnull=False)),
    )


def users_queryset(params, now):
    qs = (User.objects.select_related('farm')
          .annotate(ai_calls_30d=Count('llm_usages', filter=Q(llm_usages__created_at__gte=now - timedelta(days=30))))
          .order_by('-date_joined'))
    search = (params.get('search') or '').strip()
    if search:
        qs = qs.filter(Q(first_name__icontains=search) | Q(last_name__icontains=search) | Q(username__icontains=search)
                       | Q(phone__icontains=search) | Q(email__icontains=search) | Q(farm__name__icontains=search))
    role = params.get('role')
    if role == 'admin':
        qs = qs.filter(Q(is_staff=True) | Q(is_superuser=True) | Q(role='admin'))
    elif role == 'farmer':
        qs = qs.filter(is_staff=False, is_superuser=False).exclude(role='admin')
    status = params.get('status')
    if status == 'active':
        qs = qs.filter(is_active=True)
    elif status == 'inactive':
        qs = qs.filter(is_active=False)
    return qs


def user_row(user):
    farm = getattr(user, 'farm', None)
    return {
        'id': str(user.id),
        'full_name': display_name(user),
        'username': user.username,
        'phone': user.phone,
        'email': user.email,
        'role': user.role,
        'role_label': user.get_role_display(),
        'is_staff': user.is_staff,
        'is_superuser': user.is_superuser,
        'is_platform_admin': bool(user.is_staff or user.is_superuser or user.role == 'admin'),
        'is_active': user.is_active,
        'date_joined': user.date_joined.isoformat(),
        'last_login': user.last_login.isoformat() if user.last_login else None,
        'farm': {'name': farm.name, 'is_demo': farm.is_demo} if farm else None,
        'ai_calls_30d': getattr(user, 'ai_calls_30d', None),
    }


# ---------------------------------------------------------------------------------------------------------------
# Usage de l'IA
# ---------------------------------------------------------------------------------------------------------------
def ai_usage(days, now):
    since = now - timedelta(days=days)
    qs = LLMUsage.objects.filter(created_at__gte=since)
    totals = qs.aggregate(
        calls=Count('id'), n_ok=Count('id', filter=Q(ok=True)), n_failed=Count('id', filter=Q(ok=False)),
        mean_latency=Avg('latency_ms', filter=Q(ok=True)),
        sum_prompt_tokens=Sum('prompt_tokens'), sum_completion_tokens=Sum('completion_tokens'),
        with_tokens=Count('id', filter=Q(prompt_tokens__isnull=False)),
        n_users=Count('user', distinct=True),
    )
    by_day = {row['day']: row for row in qs.annotate(day=TruncDate('created_at')).values('day').annotate(
        n_ok=Count('id', filter=Q(ok=True)), n_failed=Count('id', filter=Q(ok=False)))}
    series = []
    start = since.date()
    for i in range(days + 1):
        day = start + timedelta(days=i)
        if day > now.date():
            break
        row = by_day.get(day, {})
        series.append({'date': day.isoformat(), 'ok': row.get('n_ok', 0), 'failed': row.get('n_failed', 0)})

    providers = [
        {'provider': r['provider'], 'model': r['model'], 'calls': r['calls'], 'failed': r['failed'],
         'failure_pct': pct(r['failed'], r['calls']),
         'avg_latency_ms': round(r['avg_latency']) if r['avg_latency'] is not None else None}
        for r in qs.values('provider', 'model').annotate(
            calls=Count('id'), failed=Count('id', filter=Q(ok=False)),
            avg_latency=Avg('latency_ms', filter=Q(ok=True))).order_by('-calls')
    ]
    features = [{'feature': r['feature'], 'label': FEATURE_LABELS.get(r['feature'], r['feature']), 'calls': r['calls']}
                for r in qs.values('feature').annotate(calls=Count('id')).order_by('-calls')]
    errors = [{'kind': r['error_kind'] or 'inconnue', 'count': r['count']}
              for r in qs.filter(ok=False).values('error_kind').annotate(count=Count('id')).order_by('-count')]
    top = (qs.filter(user__isnull=False).values('user').annotate(calls=Count('id'), failed=Count('id', filter=Q(ok=False)))
           .order_by('-calls')[:10])
    users = {u.id: u for u in User.objects.filter(id__in=[t['user'] for t in top])}
    top_users = [{'id': str(t['user']), 'name': display_name(users.get(t['user'])), 'calls': t['calls'], 'failed': t['failed']}
                 for t in top]
    return {
        'days': days,
        'since': since.date().isoformat(),
        'calls': totals['calls'],
        'ok': totals['n_ok'],
        'failed': totals['n_failed'],
        'success_pct': pct(totals['n_ok'], totals['calls']),
        'avg_latency_ms': round(totals['mean_latency']) if totals['mean_latency'] is not None else None,
        # Les jetons ne sont connus que pour certains fournisseurs : on dit sur combien d'appels porte le total
        'tokens': {
            'input_tokens': totals['sum_prompt_tokens'], 'output_tokens': totals['sum_completion_tokens'],
            'known_for_calls': totals['with_tokens'],
        },
        'distinct_users': totals['n_users'],
        'by_day': series,
        'by_provider': providers,
        'by_feature': features,
        'errors': errors,
        'top_users': top_users,
    }


# ---------------------------------------------------------------------------------------------------------------
# Marchés et prix
# ---------------------------------------------------------------------------------------------------------------
def markets_overview():
    totals = Price.objects.aggregate(
        prices=Count('id'), wfp=Count('id', filter=Q(source='wfp')), generated=Count('id', filter=Q(source='generated')),
        last_wfp=Max('date', filter=Q(source='wfp')), last_price=Max('date'),
        products=Count('product_name', distinct=True),
    )
    other = totals['prices'] - totals['wfp'] - totals['generated']
    markets = Market.objects.annotate(
        n_prices=Count('prices'), n_wfp=Count('prices', filter=Q(prices__source='wfp')),
        n_generated=Count('prices', filter=Q(prices__source='generated')),
        last_wfp=Max('prices__date', filter=Q(prices__source='wfp')), last_price=Max('prices__date'),
    ).order_by('region', 'name')
    return {
        'markets_count': markets.count(),
        'products_count': totals['products'],
        'prices': totals['prices'],
        'wfp': totals['wfp'],
        'generated': totals['generated'],
        'other_sources': other,
        'wfp_pct': pct(totals['wfp'], totals['prices']),
        'generated_pct': pct(totals['generated'], totals['prices']),
        'last_wfp_date': totals['last_wfp'].isoformat() if totals['last_wfp'] else None,
        'last_price_date': totals['last_price'].isoformat() if totals['last_price'] else None,
        'markets': [{
            'id': str(m.id), 'name': m.name, 'region': m.region, 'prices': m.n_prices, 'wfp': m.n_wfp,
            'generated': m.n_generated, 'wfp_pct': pct(m.n_wfp, m.n_prices),
            'last_wfp_date': m.last_wfp.isoformat() if m.last_wfp else None,
            'last_price_date': m.last_price.isoformat() if m.last_price else None,
        } for m in markets],
    }


# ---------------------------------------------------------------------------------------------------------------
# Signalements de ravageurs
# ---------------------------------------------------------------------------------------------------------------
def pests_overview(days, now):
    since = now - timedelta(days=days)
    alert_since = now - timedelta(days=PEST_ALERT_WINDOW_DAYS)
    qs = PestReport.objects.filter(date_reported__gte=since)
    groups = (qs.annotate(p=Lower('pest_name'), l=Lower('location')).values('p', 'l').annotate(
        pest=Min('pest_name'), location=Min('location'), count=Count('id'),
        recent=Count('id', filter=Q(date_reported__gte=alert_since)), last=Max('date_reported'),
    ).order_by('-recent', '-count'))
    rows = [{
        'pest': g['pest'], 'location': g['location'], 'count': g['count'], 'count_alert_window': g['recent'],
        'last_report': g['last'].isoformat(), 'alert': g['recent'] >= PEST_ALERT_THRESHOLD,
    } for g in groups]
    recent = qs.select_related('user')[:50]
    return {
        'days': days,
        'since': since.date().isoformat(),
        'reports': qs.count(),
        'pests': qs.annotate(p=Lower('pest_name')).values('p').distinct().count(),
        'alerts_count': sum(1 for r in rows if r['alert']),
        'alert_rule': {'threshold': PEST_ALERT_THRESHOLD, 'window_days': PEST_ALERT_WINDOW_DAYS},
        'groups': rows,
        'recent': [{
            'id': str(r.id), 'pest': r.pest_name, 'location': r.location, 'date': r.date_reported.isoformat(),
            'description': r.description or '', 'reporter': display_name(r.user),
        } for r in recent],
    }


# ---------------------------------------------------------------------------------------------------------------
# Contenus à valider
# ---------------------------------------------------------------------------------------------------------------
def proposal_counts():
    rows = KnowledgeProposal.objects.values('status').annotate(n=Count('id'))
    counts = {s: 0 for s, _ in KnowledgeProposal.STATUS_CHOICES}
    counts.update({r['status']: r['n'] for r in rows})
    return counts


def proposal_row(p):
    return {
        'id': str(p.id),
        'guide': p.guide.name,
        'field': p.field,
        'field_label': p.get_field_display(),
        'pest_name': p.pest_name,
        'proposed_text': p.proposed_text,
        'quote': p.quote,
        'source': {'title': p.source_title, 'publisher': p.source_publisher, 'year': p.source_year, 'url': p.source_url,
                   'trusted': is_trusted_url(p.source_url)},
        'status': p.status,
        'status_label': p.get_status_display(),
        'submitted_via': p.submitted_via,
        'created_at': p.created_at.isoformat(),
        'reviewed_by': display_name(p.reviewed_by),
        'reviewed_at': p.reviewed_at.isoformat() if p.reviewed_at else None,
        'review_note': p.review_note,
    }


# ---------------------------------------------------------------------------------------------------------------
# Synthèse (en-tête de l'espace)
# ---------------------------------------------------------------------------------------------------------------
def summary(now):
    ai = LLMUsage.objects.filter(created_at__gte=now - timedelta(days=30)).aggregate(
        calls=Count('id'), failed=Count('id', filter=Q(ok=False)))
    prices = Price.objects.aggregate(total=Count('id'), wfp=Count('id', filter=Q(source='wfp')),
                                     last_wfp=Max('date', filter=Q(source='wfp')))
    pests = pests_overview(30, now)
    return {
        'users': user_counters(now),
        'ai': {'calls_30d': ai['calls'], 'failed_30d': ai['failed'], 'failure_pct': pct(ai['failed'], ai['calls'])},
        'markets': {'prices': prices['total'], 'wfp_pct': pct(prices['wfp'], prices['total']),
                    'last_wfp_date': prices['last_wfp'].isoformat() if prices['last_wfp'] else None},
        'pests': {'reports_30d': pests['reports'], 'alerts': pests['alerts_count']},
        'proposals': proposal_counts(),
        'generated_at': now.isoformat(),
    }
