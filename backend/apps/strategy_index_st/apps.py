from django.apps import AppConfig


class StrategyIndexSTConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.strategy_index_st"
    verbose_name = "Index-ST V3.4 PAPER"

    def ready(self) -> None:
        from apps.plugins.context import build_context
        from apps.plugins.registry import get_registry

        from .config import PLUGIN_ID
        from .plugin import METADATA, IndexSTPaperPlugin

        registry = get_registry()
        if registry.exists(PLUGIN_ID):
            return
        try:
            registry.register(IndexSTPaperPlugin())
            registry.validate(PLUGIN_ID)
            registry.initialize(PLUGIN_ID, build_context(METADATA))
            registry.configure(PLUGIN_ID, dict(METADATA.default_config))
        except Exception:
            import logging

            logging.getLogger("apps.strategy_index_st").exception(
                "Failed to register Index-ST PAPER plugin"
            )
