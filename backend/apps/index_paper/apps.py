from django.apps import AppConfig


class IndexPaperConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.index_paper"
    verbose_name = "Index-avg paper monitoring"

    def ready(self) -> None:
        from django.conf import settings

        if not getattr(settings, "LEGACY_INDEX_AVG_ENABLED", False):
            return
        from apps.plugins.context import build_context
        from apps.plugins.registry import get_registry

        from .plugin import METADATA, PLUGIN_ID, IndexAvgPaperPlugin

        registry = get_registry()
        if registry.exists(PLUGIN_ID):
            return
        try:
            registry.register(IndexAvgPaperPlugin())
            registry.validate(PLUGIN_ID)
            registry.initialize(PLUGIN_ID, build_context(METADATA))
            registry.configure(PLUGIN_ID, dict(METADATA.default_config))
        except Exception:
            # Plugin startup must not crash the API; registration is inspectable
            # and testable independently.
            import logging

            logging.getLogger("apps.index_paper").exception(
                "Failed to register Index-avg PAPER plugin"
            )

