"""Strategy product catalogue (no execution, no plugin logic).

This is the minimal product registry that subscriptions and entitlements reference.
Phase 5 (plugin system) will extend strategy metadata/lifecycle separately.
"""
from django.apps import AppConfig


class CatalogConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.catalog"
    verbose_name = "Strategy Catalogue"
