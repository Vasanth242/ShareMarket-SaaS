"""Unversioned health endpoints."""
from django.urls import path

from apps.core.views import HealthSummaryView, LivenessView, ReadinessView

urlpatterns = [
    path("", HealthSummaryView.as_view(), name="health-summary"),
    path("live/", LivenessView.as_view(), name="health-live"),
    path("ready/", ReadinessView.as_view(), name="health-ready"),
]
