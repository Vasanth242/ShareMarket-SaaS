"""Versioned API (v1) foundation."""
from django.urls import path

from apps.core.views import ApiRootView, ReadinessView

urlpatterns = [
    path("", ApiRootView.as_view(), name="api-root"),
    path("health/", ReadinessView.as_view(), name="api-health"),
]
