from django.contrib import admin

from .models import Employee, Equipment, Farm, MaintenanceRecord, PayrollPayment, Plot


@admin.register(Farm)
class FarmAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'region', 'total_area_ha', 'created_at')
    search_fields = ('name', 'region', 'owner__username')


@admin.register(Plot)
class PlotAdmin(admin.ModelAdmin):
    list_display = ('name', 'farm', 'area_ha', 'soil_type', 'irrigation')
    list_filter = ('soil_type', 'irrigation')


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'farm', 'position', 'contract_type', 'pay_basis', 'pay_rate', 'is_active')
    list_filter = ('contract_type', 'is_active')


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'farm', 'equipment_type', 'condition', 'next_maintenance_date')
    list_filter = ('equipment_type', 'condition')


admin.site.register(PayrollPayment)
admin.site.register(MaintenanceRecord)
