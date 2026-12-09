"""Strategy runtime app configuration."""
from django.apps import AppConfig


class StrategyRuntimeConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.strategy_runtime"
    verbose_name = "Strategy Runtime"

    def ready(self) -> None:
        # Phase 2: interfaces only. No supervisor process, no workers.
        pass
