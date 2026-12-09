"""Jobs app configuration."""
from django.apps import AppConfig


class JobsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.jobs"
    verbose_name = "Background Jobs"

    def ready(self) -> None:
        # Phase 2: no background backend is started. Interface only.
        pass
