from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r'plots', views.PlotViewSet, basename='enterprise-plots')
router.register(r'employees', views.EmployeeViewSet, basename='enterprise-employees')
router.register(r'payroll', views.PayrollPaymentViewSet, basename='enterprise-payroll')
router.register(r'equipment', views.EquipmentViewSet, basename='enterprise-equipment')
router.register(r'maintenance', views.MaintenanceRecordViewSet, basename='enterprise-maintenance')

urlpatterns = [
    path('farm/', views.FarmView.as_view(), name='enterprise-farm'),
    path('preferences/', views.PreferenceView.as_view(), name='enterprise-preferences'),
    path('overview/', views.OverviewView.as_view(), name='enterprise-overview'),
    path('reports/', views.ReportView.as_view(), name='enterprise-reports'),
    path('ai/', views.EnterpriseAIView.as_view(), name='enterprise-ai'),
    path('', include(router.urls)),
]
