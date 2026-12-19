from django.urls import path

from .live_views import LiveMarketDataView
from .watchlist_views import WatchlistDetailView, WatchlistView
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
    path("marketdata/live/", LiveMarketDataView.as_view(), name="marketdata-live"),
    path("marketdata/watchlist/", WatchlistView.as_view(), name="marketdata-watchlist"),
    path(
        "marketdata/watchlist/<uuid:pk>/",
        WatchlistDetailView.as_view(),
        name="marketdata-watchlist-detail",
    ),
]
