from django.urls import path

from .views import (
    EventListView,
    HealthView,
    IngestView,
    ManualCloseView,
    OrderListView,
    OverviewView,
    PositionListView,
    RuntimeStartView,
    RuntimeStatusView,
    RuntimeStopView,
    TradeListView,
)

urlpatterns = [
    path("index-paper/overview/", OverviewView.as_view(), name="index-paper-overview"),
    path("index-paper/events/", EventListView.as_view(), name="index-paper-events"),
    path("index-paper/orders/", OrderListView.as_view(), name="index-paper-orders"),
    path("index-paper/positions/", PositionListView.as_view(), name="index-paper-positions"),
    path("index-paper/trades/", TradeListView.as_view(), name="index-paper-trades"),
    path("index-paper/health/", HealthView.as_view(), name="index-paper-health"),
    path("index-paper/ingest/", IngestView.as_view(), name="index-paper-ingest"),
    path(
        "index-paper/runtime/",
        RuntimeStatusView.as_view(),
        name="index-paper-runtime",
    ),
    path(
        "index-paper/runtime/start/",
        RuntimeStartView.as_view(),
        name="index-paper-runtime-start",
    ),
    path(
        "index-paper/runtime/stop/",
        RuntimeStopView.as_view(),
        name="index-paper-runtime-stop",
    ),
    path(
        "index-paper/positions/<str:position_id>/manual-close/",
        ManualCloseView.as_view(),
        name="index-paper-manual-close",
    ),
]
