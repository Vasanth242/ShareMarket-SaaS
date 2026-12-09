"""Health, readiness and API root views."""
from __future__ import annotations

import logging

from django.db import connection
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger("apps.health")

SERVICE_NAME = "trading-platform-api"
PLATFORM_VERSION = "0.2.0"


def _now() -> str:
    return timezone.now().isoformat()


def _database_ok() -> bool:
    try:
        connection.ensure_connection()
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return True
    except Exception:  # noqa: BLE001 - readiness must never raise
        logger.exception("Database readiness check failed")
        return False


class LivenessView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]

    def get(self, request):  # type: ignore[no-untyped-def]
        return Response(
            {
                "status": "ok",
                "check": "liveness",
                "service": SERVICE_NAME,
                "time": _now(),
            }
        )


class ReadinessView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]

    def get(self, request):  # type: ignore[no-untyped-def]
        db_ok = _database_ok()
        payload = {
            "status": "ok" if db_ok else "error",
            "check": "readiness",
            "service": SERVICE_NAME,
            "time": _now(),
            "checks": {"database": {"status": "ok" if db_ok else "error"}},
        }
        return Response(payload, status=200 if db_ok else 503)


class HealthSummaryView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]

    def get(self, request):  # type: ignore[no-untyped-def]
        db_ok = _database_ok()
        return Response(
            {
                "status": "ok" if db_ok else "degraded",
                "service": SERVICE_NAME,
                "version": PLATFORM_VERSION,
                "time": _now(),
                "checks": {
                    "api": {"status": "ok"},
                    "database": {"status": "ok" if db_ok else "error"},
                },
            },
            status=200 if db_ok else 503,
        )


class ApiRootView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]

    def get(self, request):  # type: ignore[no-untyped-def]
        return Response(
            {
                "name": SERVICE_NAME,
                "platform_version": PLATFORM_VERSION,
                "api_version": request.version or "v1",
                "status": "foundation",
            }
        )
