"""Stocks et achats : fournisseurs, achats (entrée en stock + dépense), seuils d'alerte et sorties."""
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import permissions, serializers, views
from rest_framework.response import Response

from apps.finances.categories import CATEGORY_CHOICES, category_label
from apps.inventory.models import StockItem
from apps.inventory.services import change_stock, create_stock_item

from .models import Purchase, StockThreshold, Supplier
from .serializers import _FarmScopedSerializer
from .views import _FarmScopedViewSet, filter_by_dates, get_farm


class SupplierSerializer(_FarmScopedSerializer):
    total_purchases = serializers.SerializerMethodField()

    class Meta:
        model = Supplier
        fields = ['id', 'name', 'phone', 'products', 'notes', 'total_purchases']

    def get_total_purchases(self, obj):
        return float(sum((p.amount for p in obj.purchases.all()), 0))


class PurchaseSerializer(_FarmScopedSerializer):
    supplier = serializers.PrimaryKeyRelatedField(queryset=Supplier.objects.all(), allow_null=True, required=False)
    supplier_name = serializers.CharField(source='supplier.name', read_only=True, default=None)
    category = serializers.ChoiceField(choices=CATEGORY_CHOICES, required=False, allow_blank=True)
    category_label = serializers.SerializerMethodField()
    unit = serializers.CharField(required=False, allow_blank=True, max_length=50)

    class Meta:
        model = Purchase
        fields = ['id', 'supplier', 'supplier_name', 'item_name', 'quantity', 'unit', 'amount', 'category',
                  'category_label', 'date']

    def get_category_label(self, obj):
        return category_label(obj.expense_category)

    def validate_supplier(self, supplier):
        return self._check_same_farm(supplier, "Fournisseur")

    def validate_quantity(self, value):
        if not value > 0:
            raise serializers.ValidationError("La quantité doit être supérieure à 0.")
        return value

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Le montant doit être supérieur à 0.")
        return value

    def validate(self, attrs):
        item = StockItem.objects.filter(user=self.farm.owner, name__iexact=attrs['item_name'].strip()).first()
        unit = (attrs.get('unit') or '').strip()
        if item is None and not unit:
            raise serializers.ValidationError({'unit': "Nouvel article : indiquez l'unité (kg, sacs, litres…)."})
        if item is not None and unit and unit.lower() != item.unit.lower():
            raise serializers.ValidationError({'unit': f"Cet article est compté en {item.unit}."})
        attrs['item_name'] = item.name if item else attrs['item_name'].strip()
        attrs['unit'] = item.unit if item else unit
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        owner = validated_data['farm'].owner
        name, quantity = validated_data['item_name'], validated_data['quantity']
        item = StockItem.objects.select_for_update().filter(user=owner, name__iexact=name).first()
        if item:
            change_stock(item, item.quantity + quantity, reason='purchase', note='Achat')
        else:
            item = create_stock_item(owner, name, quantity, validated_data['unit'], reason='purchase', note='Achat')
        return Purchase.objects.create(item=item, **validated_data)


class SupplierViewSet(_FarmScopedViewSet):
    model = Supplier
    serializer_class = SupplierSerializer

    def get_queryset(self):
        return super().get_queryset().prefetch_related('purchases')


class PurchaseViewSet(_FarmScopedViewSet):
    model = Purchase
    serializer_class = PurchaseSerializer
    http_method_names = ['get', 'post', 'delete', 'head', 'options']  # un achat faux se supprime et se ressaisit

    def get_queryset(self):
        qs = super().get_queryset().select_related('supplier')
        return filter_by_dates(qs, self.request.query_params) if self.action == 'list' else qs


def stock_rows(owner):
    """Articles du stock ; en alerte sous le seuil choisi, sinon selon la règle générale."""
    rows = []
    for item in StockItem.objects.filter(user=owner).select_related('threshold').order_by('name'):
        threshold = getattr(item, 'threshold', None)
        minimum = threshold.min_quantity if threshold else None
        rows.append({'id': str(item.id), 'name': item.name, 'quantity': item.quantity, 'unit': item.unit,
                     'min_quantity': minimum,
                     'alert': item.quantity <= minimum if minimum is not None else item.alert_status})
    return rows


class StockListView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(stock_rows(get_farm(request.user).owner))


class StockItemView(views.APIView):
    """``min_quantity`` fixe le seuil d'alerte (vide pour le retirer) ; ``use`` sort une quantité du stock."""
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def patch(self, request, pk):
        owner = get_farm(request.user).owner
        item = get_object_or_404(StockItem.objects.select_for_update().filter(user=owner), pk=pk)
        number = serializers.FloatField(min_value=0)
        if 'use' in request.data:
            used = number.run_validation(request.data['use'])
            if not 0 < used <= item.quantity:
                raise serializers.ValidationError(
                    {'detail': f"Indiquez une quantité entre 0 et {item.quantity:g} {item.unit}."})
            change_stock(item, item.quantity - used, reason='manual', note="Utilisation sur l'exploitation")
        if 'min_quantity' in request.data:
            if request.data['min_quantity'] in (None, ''):
                StockThreshold.objects.filter(item=item).delete()
            else:
                StockThreshold.objects.update_or_create(
                    item=item, defaults={'min_quantity': number.run_validation(request.data['min_quantity'])})
        return Response(next(r for r in stock_rows(owner) if r['id'] == str(item.id)))
