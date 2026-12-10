from django.urls import path

from . import views

urlpatterns = [
    path('access/', views.AccessView.as_view(), name='admin-access'),
    path('summary/', views.SummaryView.as_view(), name='admin-summary'),
    path('users/', views.UserListView.as_view(), name='admin-users'),
    path('users/<uuid:pk>/', views.UserDetailView.as_view(), name='admin-user'),
    path('ai-usage/', views.AIUsageView.as_view(), name='admin-ai-usage'),
    path('markets/', views.MarketsView.as_view(), name='admin-markets'),
    path('pests/', views.PestsView.as_view(), name='admin-pests'),
    path('proposals/', views.ProposalListView.as_view(), name='admin-proposals'),
    path('proposals/<uuid:pk>/approve/', views.ProposalDecisionView.as_view(), {'decision': 'approve'}, name='admin-proposal-approve'),
    path('proposals/<uuid:pk>/reject/', views.ProposalDecisionView.as_view(), {'decision': 'reject'}, name='admin-proposal-reject'),
]
