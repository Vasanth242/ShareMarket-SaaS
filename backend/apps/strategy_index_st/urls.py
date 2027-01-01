from django.urls import path

from .views import (
    IndexSTEventListView,
    IndexSTPerformanceView,
    IndexSTPositionsView,
    IndexSTStatusView,
    IndexSTTradesView,
)

urlpatterns = [
    path("index-st/status/", IndexSTStatusView.as_view(), name="index-st-status"),
    path("index-st/events/", IndexSTEventListView.as_view(), name="index-st-events"),
    path(
        "index-st/positions/",
        IndexSTPositionsView.as_view(),
        name="index-st-positions",
    ),
    path("index-st/trades/", IndexSTTradesView.as_view(), name="index-st-trades"),
    path(
        "index-st/performance/",
        IndexSTPerformanceView.as_view(),
        name="index-st-performance",
    ),
]
