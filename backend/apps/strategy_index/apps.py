from django.apps import AppConfig


class StrategyIndexConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.strategy_index"
    verbose_name = "Index-avg Strategy"

    def ready(self) -> None:
        from .bootstrap import register_index_plugin

        register_index_plugin()
