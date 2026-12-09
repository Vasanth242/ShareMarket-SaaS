"""Strategy plugin system (contract, registry, trusted built-ins)."""
from django.apps import AppConfig


class PluginsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.plugins"
    verbose_name = "Strategy Plugins"

    def ready(self) -> None:
        # Register the trusted built-in (dummy) plugins and drive them to READY
        # in-memory. No trading, no DB writes, no external calls.
        from .bootstrap import register_builtin_plugins

        register_builtin_plugins()
