"""Broker app: registry + built-in trusted adapters (no network)."""
from django.apps import AppConfig


class BrokersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.brokers"
    verbose_name = "Brokers"

    def ready(self) -> None:
        from .bootstrap import register_builtin_brokers

        register_builtin_brokers()
