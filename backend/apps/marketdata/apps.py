"""Market-data foundation (broker-independent; synthetic fixtures only in Phase 8)."""
from django.apps import AppConfig


class MarketDataConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.marketdata"
    verbose_name = "Market Data"
