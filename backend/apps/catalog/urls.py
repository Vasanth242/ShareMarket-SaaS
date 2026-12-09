from django.urls import path

from .views import StrategyCatalogueDetailView, StrategyCatalogueListView

urlpatterns = [
    path("strategies/", StrategyCatalogueListView.as_view(), name="strategies"),
    path(
        "strategies/<slug:slug>/",
        StrategyCatalogueDetailView.as_view(),
        name="strategy-detail",
    ),
]
