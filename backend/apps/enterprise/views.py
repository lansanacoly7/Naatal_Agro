import csv
import datetime
import uuid

from django.core.exceptions import ObjectDoesNotExist
from django.http import HttpResponse
from rest_framework import status, views, viewsets
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from apps.agriculture.models import Crop

from . import services
from .access import TeamPermission
from .models import Employee, Equipment, Farm, MaintenanceRecord, PayrollPayment, Plot, UserPreference
from .serializers import (EmployeeSerializer, EquipmentSerializer, FarmSerializer, MaintenanceRecordSerializer,
                          PayrollPaymentSerializer, PlotSerializer, UserPreferenceSerializer)

MAX_PERIOD_DAYS = 366 * 5
NO_FARM = "Aucune exploitation n'est encore créée pour ce compte."


def get_farm(user):
    farm = Farm.objects.filter(owner=user).select_related('owner').first()
    if farm is None:
        farm = Farm.objects.filter(members__user=user).select_related('owner').first()
    if farm is None:
        raise NotFound({'detail': NO_FARM, 'code': 'no_farm'})
    return farm


def parse_period(params, today=None):
    """Période ``start``/``end`` (AAAA-MM-JJ). Par défaut : du 1er janvier de l'année en cours à aujourd'hui."""
    today = today or datetime.date.today()
    try:
        start = datetime.date.fromisoformat(params['start']) if params.get('start') else today.replace(month=1, day=1)
        end = datetime.date.fromisoformat(params['end']) if params.get('end') else today
    except ValueError:
        raise ValidationError({'detail': "Date invalide : utilisez le format AAAA-MM-JJ."})
    if start > end:
        raise ValidationError({'detail': "La date de début doit précéder la date de fin."})
    if (end - start).days > MAX_PERIOD_DAYS:
        raise ValidationError({'detail': "Période trop longue (5 ans au maximum)."})
    return start, end


def filter_by_dates(queryset, params):
    """Filtre facultatif ``start``/``end`` sur le champ ``date`` d'une liste."""
    if not (params.get('start') or params.get('end')):
        return queryset
    start, end = parse_period(params)
    return queryset.filter(date__gte=start, date__lte=end)


def parse_scope(farm, params):
    """Filtres facultatifs ``plot`` et ``crop`` : un identifiant étranger à l'exploitation est refusé."""
    found = {}
    for key, queryset in (('plot', Plot.objects.filter(farm=farm).prefetch_related('crops')),
                          ('crop', Crop.objects.filter(user=farm.owner))):
        value = params.get(key)
        if not value:
            found[key] = None
            continue
        try:
            found[key] = queryset.get(pk=uuid.UUID(str(value)))
        except (ValueError, ObjectDoesNotExist):
            raise ValidationError({'detail': "Filtre inconnu pour cette exploitation."})
    return found['plot'], found['crop']


class FarmView(views.APIView):
    """L'exploitation du compte connecté : lecture, création (première visite) et modification."""
    permission_classes = [TeamPermission]

    def get(self, request):
        return Response(FarmSerializer(get_farm(request.user)).data)

    def post(self, request):
        if Farm.objects.filter(owner=request.user).exists():
            return Response({'detail': "Ce compte a déjà une exploitation."}, status=status.HTTP_409_CONFLICT)
        serializer = FarmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(owner=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def patch(self, request):
        serializer = FarmSerializer(get_farm(request.user), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class PreferenceView(views.APIView):
    """Réglages personnels (photo, thème, période par défaut…). Disponibles même sans exploitation."""
    permission_classes = [TeamPermission]

    def get(self, request):
        preference, _ = UserPreference.objects.get_or_create(user=request.user)
        return Response(UserPreferenceSerializer(preference).data)

    def patch(self, request):
        preference, _ = UserPreference.objects.get_or_create(user=request.user)
        serializer = UserPreferenceSerializer(preference, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class _FarmScopedViewSet(viewsets.ModelViewSet):
    """Chaque requête est limitée à l'exploitation du compte connecté : un id d'une autre exploitation donne 404."""
    permission_classes = [TeamPermission]
    model = None

    def get_farm(self):
        if not hasattr(self, '_farm'):
            self._farm = get_farm(self.request.user)
        return self._farm

    def get_queryset(self):
        return self.model.objects.filter(farm=self.get_farm())

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['farm'] = self.get_farm()
        return context

    def perform_create(self, serializer):
        serializer.save(farm=self.get_farm())


class PlotViewSet(_FarmScopedViewSet):
    model = Plot
    serializer_class = PlotSerializer

    def get_queryset(self):
        return super().get_queryset().prefetch_related('crops')


class EmployeeViewSet(_FarmScopedViewSet):
    model = Employee
    serializer_class = EmployeeSerializer

    def get_queryset(self):
        qs = super().get_queryset().select_related('plot')
        active = self.request.query_params.get('active')
        if active in ('true', 'false'):
            qs = qs.filter(is_active=active == 'true')
        return qs


class PayrollPaymentViewSet(_FarmScopedViewSet):
    model = PayrollPayment
    serializer_class = PayrollPaymentSerializer

    def get_queryset(self):
        qs = super().get_queryset().select_related('employee')
        employee = self.request.query_params.get('employee')
        if employee:
            qs = qs.filter(employee_id=employee)
        return filter_by_dates(qs, self.request.query_params) if self.action == 'list' else qs


class EquipmentViewSet(_FarmScopedViewSet):
    model = Equipment
    serializer_class = EquipmentSerializer

    def get_queryset(self):
        return super().get_queryset().prefetch_related('maintenance_records')


class MaintenanceRecordViewSet(_FarmScopedViewSet):
    model = MaintenanceRecord
    serializer_class = MaintenanceRecordSerializer

    def get_queryset(self):
        qs = super().get_queryset().select_related('equipment')
        equipment = self.request.query_params.get('equipment')
        if equipment:
            qs = qs.filter(equipment_id=equipment)
        return filter_by_dates(qs, self.request.query_params) if self.action == 'list' else qs


class OverviewView(views.APIView):
    permission_classes = [TeamPermission]

    def get(self, request):
        farm = get_farm(request.user)
        start, end = parse_period(request.query_params)
        plot, crop = parse_scope(farm, request.query_params)
        return Response(services.overview(farm, start, end, plot=plot, crop=crop))


REPORT_SECTIONS = ('finances', 'monthly', 'expenses', 'plots', 'crops', 'workforce', 'equipment', 'stock')


def _fmt(value):
    """Valeur pour le CSV : « non calculable » plutôt qu'une case vide ou un 0."""
    if value is None:
        return 'non calculable'
    if isinstance(value, float):
        return f"{value:.2f}".replace('.', ',')
    return value


def report_csv(data, sections, farm):
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    filename = f"rapport-{data['period']['start']}-{data['period']['end']}.csv"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    response.write('﻿')  # BOM : Excel lit correctement les accents
    w = csv.writer(response, delimiter=';')
    w.writerow([f"Rapport Naatal Agro — {farm.name}"])
    w.writerow(['Période', data['period']['start'], data['period']['end']])
    w.writerow(['Montants en FCFA'])
    for label, key in (('Parcelle', 'plot'), ('Culture', 'crop')):
        if data['filter'][key]:
            w.writerow([label, data['filter'][key]['name']])
    w.writerow([])
    fin = data['finance']
    if 'finances' in sections:
        w.writerow(['FINANCES', 'Période', 'Période précédente', 'Évolution (%)'])
        labels = [('revenue', "Chiffre d'affaires"), ('expenses', 'Dépenses'), ('net_profit', 'Bénéfice net')]
        for key, label in labels:
            w.writerow([label, _fmt(fin['current'][key]), _fmt(fin['previous'][key]), _fmt(fin['change_pct'][key])])
        w.writerow(['Marge nette (%)', _fmt(fin['current']['net_margin_pct']), _fmt(fin['previous']['net_margin_pct'])])
        w.writerow(['Bénéfice par hectare', _fmt(fin['profit_per_ha'])])
        w.writerow([])
    if 'monthly' in sections:
        w.writerow(['ÉVOLUTION MENSUELLE', 'Revenus', 'Dépenses', 'Bénéfice'])
        for m in data['monthly']:
            w.writerow([m['label'], _fmt(m['revenue']), _fmt(m['expenses']), _fmt(m['net_profit'])])
        w.writerow([])
    if 'expenses' in sections:
        w.writerow(['DÉPENSES PAR CATÉGORIE', 'Montant', 'Part (%)'])
        for row in data['expenses_by_category']:
            w.writerow([row['label'], _fmt(row['amount']), _fmt(row['share_pct'])])
        w.writerow([])
    for key, title, name_field in (('plots', 'PARCELLES', 'name'), ('crops', 'CULTURES', 'name')):
        if key not in sections:
            continue
        w.writerow([title, 'Surface (ha)', 'Revenus', 'Coûts', 'Bénéfice', 'Bénéfice/ha', 'Récolte'])
        for row in data[key]:
            harvest = ', '.join(f"{h['quantity']} {h['unit']} ({_fmt(h['yield_per_ha'])}/ha)" for h in row['harvest'])
            w.writerow([row[name_field], _fmt(float(row['area_ha'])), _fmt(row['revenue']), _fmt(row['costs']),
                        _fmt(row['profit']), _fmt(row['profit_per_ha']), harvest or 'aucune'])
        w.writerow([])
    if 'workforce' in sections:
        wf = data['workforce']
        w.writerow(['EMPLOYÉS'])
        w.writerow(['Effectif actif', wf['headcount']])
        w.writerow(['Masse salariale mensuelle prévue', _fmt(wf['monthly_payroll'])])
        w.writerow(['Salaires versés sur la période', _fmt(wf['paid_in_period'])])
        w.writerow(["Coût de main-d'œuvre par hectare", _fmt(wf['labour_cost_per_ha'])])
        w.writerow([])
    if 'equipment' in sections:
        eq = data['equipment']
        w.writerow(['MATÉRIEL'])
        w.writerow(['Nombre', eq['count']])
        w.writerow(["Valeur d'achat connue", _fmt(eq['purchase_value'])])
        w.writerow(["Coût d'entretien sur la période", _fmt(eq['maintenance_cost_in_period'])])
        for e in eq['maintenance_overdue']:
            w.writerow(['Entretien en retard', e['name'], e['next_maintenance_date']])
        w.writerow([])
    if 'stock' in sections:
        w.writerow(['STOCK', 'Quantité', 'Unité', 'Alerte'])
        for item in data['stock']['items']:
            w.writerow([item['name'], _fmt(float(item['quantity'])), item['unit'], 'oui' if item['alert'] else 'non'])
    return response


class ReportView(views.APIView):
    """Rapport sur une période : JSON (aperçu, page imprimable) ou CSV (``?export=csv``)."""
    permission_classes = [TeamPermission]

    def get(self, request):
        farm = get_farm(request.user)
        start, end = parse_period(request.query_params)
        requested = [s for s in request.query_params.get('sections', '').split(',') if s]
        unknown = [s for s in requested if s not in REPORT_SECTIONS]
        if unknown:
            raise ValidationError({'detail': f"Section(s) inconnue(s) : {', '.join(unknown)}."})
        sections = requested or list(REPORT_SECTIONS)
        plot, crop = parse_scope(farm, request.query_params)
        data = services.overview(farm, start, end, plot=plot, crop=crop)
        if request.query_params.get('export') == 'csv':
            return report_csv(data, sections, farm)
        data['sections'] = sections
        return Response(data)
