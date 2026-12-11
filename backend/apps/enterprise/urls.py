from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import extras, stock, tasks, team, views
from .assistant import views as assistant

router = DefaultRouter()
router.register(r'plots', views.PlotViewSet, basename='enterprise-plots')
router.register(r'employees', views.EmployeeViewSet, basename='enterprise-employees')
router.register(r'payroll', views.PayrollPaymentViewSet, basename='enterprise-payroll')
router.register(r'equipment', views.EquipmentViewSet, basename='enterprise-equipment')
router.register(r'suppliers', stock.SupplierViewSet, basename='enterprise-suppliers')
router.register(r'purchases', stock.PurchaseViewSet, basename='enterprise-purchases')
router.register(r'tasks', tasks.TaskViewSet, basename='enterprise-tasks')
router.register(r'team', team.MemberViewSet, basename='enterprise-team')
router.register(r'transactions', team.FarmTransactionViewSet, basename='enterprise-transactions')
router.register(r'sales', team.FarmSaleViewSet, basename='enterprise-sales')
router.register(r'crops', team.FarmCropViewSet, basename='enterprise-crops')
router.register(r'invoices', extras.InvoiceViewSet, basename='enterprise-invoices')
router.register(r'maintenance', views.MaintenanceRecordViewSet, basename='enterprise-maintenance')

urlpatterns = [
    path('stock/', stock.StockListView.as_view(), name='enterprise-stock'),
    path('stock/<uuid:pk>/', stock.StockItemView.as_view(), name='enterprise-stock-item'),
    path('attendance/', extras.AttendanceView.as_view(), name='enterprise-attendance'),
    path('budget/', extras.BudgetView.as_view(), name='enterprise-budget'),
    path('weather/', extras.WeatherView.as_view(), name='enterprise-weather'),
    path('farm/', views.FarmView.as_view(), name='enterprise-farm'),
    path('preferences/', views.PreferenceView.as_view(), name='enterprise-preferences'),
    path('overview/', views.OverviewView.as_view(), name='enterprise-overview'),
    path('reports/', views.ReportView.as_view(), name='enterprise-reports'),
    path('assistant/status/', assistant.StatusView.as_view(), name='assistant-status'),
    path('assistant/ask/', assistant.AskView.as_view(), name='assistant-ask'),
    path('assistant/conversations/', assistant.ConversationListView.as_view(), name='assistant-conversations'),
    path('assistant/conversations/<uuid:pk>/', assistant.ConversationView.as_view(), name='assistant-conversation'),
    path('assistant/actions/<uuid:pk>/confirm/', assistant.ActionView.as_view(), {'decision': 'confirm'},
         name='assistant-confirm'),
    path('assistant/actions/<uuid:pk>/cancel/', assistant.ActionView.as_view(), {'decision': 'cancel'},
         name='assistant-cancel'),
    path('assistant/documents/', assistant.DocumentListView.as_view(), name='assistant-documents'),
    path('assistant/documents/<uuid:pk>/', assistant.DocumentView.as_view(), name='assistant-document'),
    path('', include(router.urls)),
]
