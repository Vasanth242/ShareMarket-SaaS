"""Centralized API error handling (consistent shape, no secret leakage)."""
from __future__ import annotations

import logging
from typing import Any

from django.http import JsonResponse
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger("apps.api")


def _request_id(request: Any) -> str:
    return getattr(request, "request_id", "-") if request is not None else "-"


def _message_from_data(data: Any) -> str:
    if isinstance(data, dict):
        if "detail" in data:
            return str(data["detail"])
        return "Validation failed"
    if isinstance(data, list) and data:
        return str(data[0])
    return "Request failed"


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response:
    response = drf_exception_handler(exc, context)
    request = context.get("request")

    if response is not None:
        data = response.data
        response.data = {
            "error": {
                "code": response.status_code,
                "message": _message_from_data(data),
                "details": data,
                "request_id": _request_id(request),
            }
        }
        return response

    # Unhandled exception: log full detail server-side, return a safe message.
    logger.error("Unhandled API exception", exc_info=exc)
    return Response(
        {
            "error": {
                "code": 500,
                "message": "Internal server error",
                "request_id": _request_id(request),
            }
        },
        status=500,
    )


def not_found(request, exception=None):  # type: ignore[no-untyped-def]
    return JsonResponse(
        {
            "error": {
                "code": 404,
                "message": "Not found",
                "request_id": _request_id(request),
            }
        },
        status=404,
    )


def server_error(request):  # type: ignore[no-untyped-def]
    return JsonResponse(
        {
            "error": {
                "code": 500,
                "message": "Internal server error",
                "request_id": _request_id(request),
            }
        },
        status=500,
    )
