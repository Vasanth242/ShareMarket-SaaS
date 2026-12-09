from django.urls import path

from .views import DailyLossView, RiskConfigurationView, RiskDecisionListView

urlpatterns = [
    path("risk/configuration/", RiskConfigurationView.as_view(), name="risk-config"),
    path("risk/decisions/", RiskDecisionListView.as_view(), name="risk-decisions"),
    path("risk/daily-loss/", DailyLossView.as_view(), name="risk-daily-loss"),
]
