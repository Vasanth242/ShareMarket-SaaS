"""Core app configuration."""
from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _apply_sqlite_pragmas(sender, connection, **kwargs) -> None:
    if connection.vendor != "sqlite":
        return
    with connection.cursor() as cursor:
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.execute("PRAGMA synchronous=NORMAL;")


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    verbose_name = "Core"

    def ready(self) -> None:
        connection_created.connect(
            _apply_sqlite_pragmas, dispatch_uid="apps.core.sqlite_pragmas"
        )
