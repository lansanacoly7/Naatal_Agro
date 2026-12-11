"""Factures, présences, budget prévu/réel et météo par parcelle."""
import datetime
from collections import defaultdict

from django.db import transaction
from rest_framework import serializers, views
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.finances.categories import CATEGORY_CHOICES
from apps.finances.models import Transaction
from apps.weather import services as weather

from . import services
from .access import TeamPermission
from .models import Attendance, BudgetLine, Invoice
from .serializers import _FarmScopedSerializer
from .views import _FarmScopedViewSet, get_farm


# ---------------------------------------------------------------- Factures
class InvoiceSerializer(_FarmScopedSerializer):
    number = serializers.CharField(read_only=True)
    total = serializers.DecimalField(max_digits=16, decimal_places=2, read_only=True)
    due_date = serializers.DateField(required=False)

    class Meta:
        model = Invoice
        fields = ['id', 'number', 'client_name', 'client_phone', 'label', 'quantity', 'unit_price', 'total', 'date',
                  'due_date', 'paid_date']
        read_only_fields = ['paid_date']
        validators = []  # le numéro est attribué par le serveur

    def validate(self, attrs):
        for key in ('quantity', 'unit_price'):
            if key in attrs and attrs[key] <= 0:
                raise serializers.ValidationError({key: "Doit être supérieur à 0."})
        if not self.instance:
            attrs.setdefault('due_date', attrs['date'] + datetime.timedelta(days=30))
        return attrs

    def create(self, validated_data):
        farm, year = validated_data['farm'], validated_data['date'].year
        last = Invoice.objects.filter(farm=farm, number__startswith=f'F{year}-').order_by('-number').first()
        rank = int(last.number.split('-')[1]) + 1 if last else 1
        return Invoice.objects.create(number=f'F{year}-{rank:04d}', **validated_data)


class InvoiceViewSet(_FarmScopedViewSet):
    model = Invoice
    serializer_class = InvoiceSerializer
    http_method_names = ['get', 'post', 'delete', 'head', 'options']

    @action(detail=True, methods=['post'])
    def pay(self, request, pk=None):
        with transaction.atomic():
            invoice = self.get_queryset().select_for_update().filter(pk=self.get_object().pk).get()
            if invoice.paid_date:
                raise serializers.ValidationError({'detail': "Cette facture est déjà payée."})
            invoice.paid_date = datetime.date.today()
            invoice.transaction = Transaction.objects.create(
                user=self.get_farm().owner, transaction_type='income', amount=invoice.total, date=invoice.paid_date,
                description=f"Facture {invoice.number} — {invoice.client_name}"[:255])
            invoice.save(update_fields=['paid_date', 'transaction'])
        return Response(self.get_serializer(invoice).data)

    @transaction.atomic
    def perform_destroy(self, instance):
        if instance.transaction_id:
            Transaction.objects.filter(pk=instance.transaction_id).delete()
        instance.delete()


# ---------------------------------------------------------------- Présences
def _parse_date(value):
    try:
        return datetime.date.fromisoformat(value) if value else datetime.date.today()
    except (TypeError, ValueError):
        raise serializers.ValidationError({'detail': "Date invalide (AAAA-MM-JJ)."})


class AttendanceView(views.APIView):
    """Pointage d'un jour, et jours travaillés dans le mois de ce jour avec le salaire correspondant."""
    permission_classes = [TeamPermission]

    def get(self, request):
        farm = get_farm(request.user)
        day = _parse_date(request.query_params.get('date'))
        days = defaultdict(int)
        present = set()
        for a in Attendance.objects.filter(farm=farm, date__year=day.year, date__month=day.month):
            days[a.employee_id] += 1
            if a.date == day:
                present.add(a.employee_id)
        rows = []
        for e in farm.employees.filter(is_active=True):
            worked = days[e.id]
            due = e.pay_rate * worked if e.pay_basis == 'daily' else e.pay_rate
            rows.append({'id': str(e.id), 'name': e.full_name, 'position': e.position, 'daily': e.pay_basis == 'daily',
                         'present': e.id in present, 'days': worked, 'due': float(due)})
        return Response({'date': day.isoformat(), 'employees': rows})

    @transaction.atomic
    def post(self, request):
        farm = get_farm(request.user)
        day = _parse_date(request.data.get('date'))
        if day > datetime.date.today():
            raise serializers.ValidationError({'detail': "On ne peut pas pointer un jour à venir."})
        present = request.data.get('present', [])
        if not isinstance(present, list):
            raise serializers.ValidationError({'detail': "Liste de présents invalide."})
        ids = {str(i) for i in present}
        chosen = [e for e in farm.employees.filter(is_active=True) if str(e.id) in ids]
        Attendance.objects.filter(farm=farm, date=day).delete()
        Attendance.objects.bulk_create([Attendance(farm=farm, employee=e, date=day) for e in chosen])
        return Response({'saved': len(chosen)})


# ---------------------------------------------------------------- Budget
def budget_rows(farm, year):
    spent = {r['category']: r['amount'] for r in services.expenses_by_category(
        farm.owner, datetime.date(year, 1, 1), datetime.date(year, 12, 31))}
    planned = {b.category: float(b.amount) for b in farm.budget_lines.filter(year=year)}
    rows = []
    for code, label in CATEGORY_CHOICES:
        plan, real = planned.get(code), spent.get(code, 0.0)
        rows.append({'category': code, 'label': label, 'planned': plan, 'spent': real,
                     'used_pct': None if not plan else round(real / plan * 100)})
    return rows


def _year(value):
    try:
        year = int(value or datetime.date.today().year)
    except (TypeError, ValueError):
        raise serializers.ValidationError({'detail': "Année invalide."})
    if not 2000 <= year <= 2100:
        raise serializers.ValidationError({'detail': "Année invalide."})
    return year


class BudgetView(views.APIView):
    permission_classes = [TeamPermission]

    def get(self, request):
        year = _year(request.query_params.get('year'))
        return Response({'year': year, 'rows': budget_rows(get_farm(request.user), year)})

    def post(self, request):
        farm = get_farm(request.user)
        year = _year(request.data.get('year'))
        category = request.data.get('category')
        if category not in dict(CATEGORY_CHOICES):
            raise serializers.ValidationError({'category': "Catégorie inconnue."})
        value = request.data.get('amount')
        if value in (None, '', 0, '0'):
            BudgetLine.objects.filter(farm=farm, year=year, category=category).delete()
        else:
            amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0).run_validation(value)
            BudgetLine.objects.update_or_create(farm=farm, year=year, category=category, defaults={'amount': amount})
        return Response({'year': year, 'rows': budget_rows(farm, year)})


# ---------------------------------------------------------------- Météo
def farm_weather(farm):
    """Météo réelle des zones de parcelles (les parcelles à moins de 3 km environ partagent une prévision)."""
    zones = defaultdict(list)
    for p in farm.plots.exclude(latitude=None).exclude(longitude=None):
        zones[(round(float(p.latitude) / 0.03), round(float(p.longitude) / 0.03))].append(p)
    result = []
    for plots in sorted(zones.values(), key=len, reverse=True)[:8]:
        lat = sum(float(p.latitude) for p in plots) / len(plots)
        lon = sum(float(p.longitude) for p in plots) / len(plots)
        zone = {'plots': [p.name for p in plots]}
        try:
            report = weather.weather_at(lat, lon)
            zone.update(available=True, current=report['current'], forecast=report['forecast'][:5],
                        advice=report['advice'], source=report['source'])
        except (weather.WeatherUnavailable, weather.OutsideSenegal) as exc:
            zone.update(available=False, message=str(exc))
        # Le service météo travaille sur une grille d'environ 10 km : des zones voisines reçoivent la même prévision
        same = next((r for r in result if r['available'] and zone['available']
                     and r['forecast'] == zone['forecast'] and r['current'] == zone['current']), None)
        if same:
            same['plots'] += zone['plots']
        else:
            result.append(zone)
    return result


class WeatherView(views.APIView):
    permission_classes = [TeamPermission]

    def get(self, request):
        return Response(farm_weather(get_farm(request.user)))
