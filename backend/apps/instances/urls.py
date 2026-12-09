from django.urls import path

from .views import (
    StrategyInstanceActionView,
    StrategyInstanceDetailView,
    StrategyInstanceHealthView,
    StrategyInstanceListCreateView,
    StrategyInstanceStateDetailView,
    StrategyInstanceStateListView,
)

urlpatterns = [
    path(
        "strategy-instances/",
        StrategyInstanceListCreateView.as_view(),
        name="strategy-instances",
    ),
    path(
        "strategy-instances/<uuid:pk>/health/",
        StrategyInstanceHealthView.as_view(),
        name="strategy-instance-health",
    ),
    path(
        "strategy-instances/<uuid:pk>/state/",
        StrategyInstanceStateListView.as_view(),
        name="strategy-instance-state",
    ),
    path(
        "strategy-instances/<uuid:pk>/state/<str:namespace>/<str:key>/",
        StrategyInstanceStateDetailView.as_view(),
        name="strategy-instance-state-detail",
    ),
    path(
        "strategy-instances/<uuid:pk>/<str:action>/",
        StrategyInstanceActionView.as_view(),
        name="strategy-instance-action",
    ),
    path(
        "strategy-instances/<uuid:pk>/",
        StrategyInstanceDetailView.as_view(),
        name="strategy-instance-detail",
    ),
]
