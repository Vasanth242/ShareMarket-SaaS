from django.urls import path

from .views import (
    CandleListView,
    InstrumentDetailView,
    InstrumentListView,
    MarketDataHealthView,
    QuoteView,
)

urlpatterns = [
    path("marketdata/health/", MarketDataHealthView.as_view(), name="marketdata-health"),
    path("marketdata/instruments/", InstrumentListView.as_view(), name="marketdata-instruments"),
    path(
        "marketdata/instruments/<str:instrument_id>/",
        InstrumentDetailView.as_view(),
        name="marketdata-instrument-detail",
    ),
    path("marketdata/candles/", CandleListView.as_view(), name="marketdata-candles"),
    path(
        "marketdata/quote/<str:instrument_id>/",
        QuoteView.as_view(),
        name="marketdata-quote",
    ),
]
