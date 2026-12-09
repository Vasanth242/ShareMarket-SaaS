"""ST Daily Touch strategy plugin (adapted from STdailytouchzerodha; paper-only)."""
from django.apps import AppConfig


class StrategyStConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.strategy_st"
    verbose_name = "ST Daily Touch Strategy"

    def ready(self) -> None:
        from .bootstrap import register_st_plugin

        register_st_plugin()
