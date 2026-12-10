from rest_framework import serializers

from apps.agriculture.models import Crop

from .models import Employee, Equipment, Farm, MaintenanceRecord, PayrollPayment, Plot, UserPreference


class FarmSerializer(serializers.ModelSerializer):
    class Meta:
        model = Farm
        fields = ['id', 'name', 'region', 'total_area_ha', 'is_demo', 'created_at', 'updated_at']
        read_only_fields = ['id', 'is_demo', 'created_at', 'updated_at']

    def validate_total_area_ha(self, value):
        if value is not None and value <= 0:
            raise serializers.ValidationError("La surface doit être supérieure à 0.")
        return value


class _FarmScopedSerializer(serializers.ModelSerializer):
    """Les relations choisies par le client sont vérifiées : elles doivent appartenir à SON exploitation."""

    @property
    def farm(self):
        return self.context['farm']

    def _check_same_farm(self, obj, label):
        if obj is not None and obj.farm_id != self.farm.id:
            raise serializers.ValidationError(f"{label} introuvable.")
        return obj


class PlotSerializer(_FarmScopedSerializer):
    crops = serializers.PrimaryKeyRelatedField(many=True, required=False, queryset=Crop.objects.all())
    soil_type_label = serializers.CharField(source='get_soil_type_display', read_only=True)
    irrigation_label = serializers.CharField(source='get_irrigation_display', read_only=True)
    crop_names = serializers.SerializerMethodField()

    class Meta:
        model = Plot
        fields = ['id', 'name', 'area_ha', 'latitude', 'longitude', 'soil_type', 'soil_type_label',
                  'irrigation', 'irrigation_label', 'crops', 'crop_names', 'notes', 'created_at']
        read_only_fields = ['id', 'created_at']

    def get_crop_names(self, obj):
        return [c.name for c in obj.crops.all()]

    def validate_area_ha(self, value):
        if value <= 0:
            raise serializers.ValidationError("La surface doit être supérieure à 0.")
        return value

    def validate_name(self, value):
        qs = Plot.objects.filter(farm=self.farm, name__iexact=value.strip())
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Une parcelle porte déjà ce nom.")
        return value.strip()

    def validate_crops(self, crops):
        owner = self.farm.owner
        for crop in crops:
            if crop.user_id != owner.id:
                raise serializers.ValidationError("Culture introuvable.")
        # Une culture n'est rattachée qu'à une parcelle : sinon ses chiffres compteraient deux fois
        other = Plot.objects.filter(farm=self.farm, crops__in=crops)
        if self.instance:
            other = other.exclude(pk=self.instance.pk)
        taken_ids = set(other.values_list('crops__id', flat=True))
        taken = [c.name for c in crops if c.id in taken_ids]
        if taken:
            raise serializers.ValidationError(
                f"Déjà rattachée(s) à une autre parcelle : {', '.join(sorted(taken))}.")
        return crops

    def validate(self, attrs):
        lat, lng = attrs.get('latitude'), attrs.get('longitude')
        if lat is not None and not (-90 <= lat <= 90):
            raise serializers.ValidationError({'latitude': "Latitude invalide."})
        if lng is not None and not (-180 <= lng <= 180):
            raise serializers.ValidationError({'longitude': "Longitude invalide."})
        return attrs


class EmployeeSerializer(_FarmScopedSerializer):
    plot = serializers.PrimaryKeyRelatedField(queryset=Plot.objects.all(), allow_null=True, required=False)
    plot_name = serializers.CharField(source='plot.name', read_only=True, default=None)
    contract_type_label = serializers.CharField(source='get_contract_type_display', read_only=True)
    pay_basis_label = serializers.CharField(source='get_pay_basis_display', read_only=True)
    monthly_cost = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True, allow_null=True)

    class Meta:
        model = Employee
        fields = ['id', 'full_name', 'position', 'phone', 'contract_type', 'contract_type_label', 'pay_basis',
                  'pay_basis_label', 'pay_rate', 'days_per_month', 'monthly_cost', 'hire_date', 'is_active',
                  'plot', 'plot_name', 'created_at']
        read_only_fields = ['id', 'created_at']

    def validate_plot(self, plot):
        return self._check_same_farm(plot, "Parcelle")

    def validate_pay_rate(self, value):
        if value < 0:
            raise serializers.ValidationError("Le salaire ne peut pas être négatif.")
        return value

    def validate_days_per_month(self, value):
        if value is not None and not 1 <= value <= 31:
            raise serializers.ValidationError("Entre 1 et 31 jours.")
        return value


class PayrollPaymentSerializer(_FarmScopedSerializer):
    employee = serializers.PrimaryKeyRelatedField(queryset=Employee.objects.all())
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)

    class Meta:
        model = PayrollPayment
        fields = ['id', 'employee', 'employee_name', 'date', 'period_label', 'days_worked', 'amount', 'note',
                  'created_at']
        read_only_fields = ['id', 'created_at']

    def validate_employee(self, employee):
        return self._check_same_farm(employee, "Employé")

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Le montant doit être supérieur à 0.")
        return value


class EquipmentSerializer(_FarmScopedSerializer):
    equipment_type_label = serializers.CharField(source='get_equipment_type_display', read_only=True)
    condition_label = serializers.CharField(source='get_condition_display', read_only=True)
    maintenance_total = serializers.SerializerMethodField()

    class Meta:
        model = Equipment
        fields = ['id', 'name', 'equipment_type', 'equipment_type_label', 'condition', 'condition_label',
                  'purchase_date', 'purchase_price', 'next_maintenance_date', 'notes', 'maintenance_total',
                  'created_at']
        read_only_fields = ['id', 'created_at']

    def get_maintenance_total(self, obj):
        return float(sum((m.cost for m in obj.maintenance_records.all()), 0))

    def validate_purchase_price(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("Le prix ne peut pas être négatif.")
        return value


class MaintenanceRecordSerializer(_FarmScopedSerializer):
    equipment = serializers.PrimaryKeyRelatedField(queryset=Equipment.objects.all())
    equipment_name = serializers.CharField(source='equipment.name', read_only=True)

    class Meta:
        model = MaintenanceRecord
        fields = ['id', 'equipment', 'equipment_name', 'date', 'description', 'cost', 'created_at']
        read_only_fields = ['id', 'created_at']

    def validate_equipment(self, equipment):
        return self._check_same_farm(equipment, "Matériel")

    def validate_cost(self, value):
        if value <= 0:
            raise serializers.ValidationError("Le coût doit être supérieur à 0.")
        return value


MAX_AVATAR_CHARS = 280_000  # environ 200 Ko d'image


class UserPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserPreference
        fields = ['avatar', 'theme', 'default_period', 'text_size', 'hidden_alerts']

    def validate_avatar(self, value):
        if not value:
            return ''
        if not value.startswith(('data:image/jpeg;base64,', 'data:image/png;base64,', 'data:image/webp;base64,')):
            raise serializers.ValidationError("Choisissez une image JPEG, PNG ou WebP.")
        if len(value) > MAX_AVATAR_CHARS:
            raise serializers.ValidationError("Image trop lourde (200 Ko au maximum).")
        return value

    def validate_hidden_alerts(self, value):
        if not isinstance(value, list) or any(v not in UserPreference.ALERT_KINDS for v in value):
            raise serializers.ValidationError("Type d'alerte inconnu.")
        return sorted(set(value))
