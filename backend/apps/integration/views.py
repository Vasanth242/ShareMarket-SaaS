"""Integration control-plane APIs.

Read-only visibility plus a disabled command lifecycle. No endpoint executes a
production operation, contacts a broker, or returns secrets.
"""
from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Strategy
from apps.permissions.permissions import HasRequiredPermissions
from apps.permissions.services import user_has_permission

from . import commands as command_services
from . import lifecycle
from .authorization import (
    AuthorizationDenied,
    AuthorizationError,
    execution_mode_for,
    grant_live_authorization,
    has_usable_live_authorization,
    request_live_authorization,
    revoke_live_authorization,
    set_strategy_mode,
)
from .models import (
    ExternalPosition,
    ExternalService,
    LiveAuthorization,
    ReconciliationIssue,
    ServiceCommand,
    StrategyExecutionMode,
    TradingAccount,
)
from .serializers import (
    CommandDecisionSerializer,
    ExecutionModeChangeSerializer,
    ExternalServiceCreateSerializer,
    ExternalServiceSerializer,
    LiveAuthorizationGrantSerializer,
    LiveAuthorizationRequestSerializer,
    LiveAuthorizationSerializer,
    ServiceCommandCreateSerializer,
    ServiceCommandSerializer,
    ServiceLifecycleEventSerializer,
    StrategyExecutionModeSerializer,
    TradingAccountCreateSerializer,
    TradingAccountSerializer,
)
from .services import freshness, latest_accepted_snapshot
from .throttles import IntegrationCommandThrottle


def _can_manage(user) -> bool:
    return user_has_permission(user, "integration.manage")


def _can_authorize(user) -> bool:
    return user_has_permission(user, "live.authorize")


def _services_for(user):
    qs = ExternalService.objects.select_related(
        "strategy", "trading_account"
    ).all()
    if _can_manage(user):
        return qs
    return qs.filter(owner=user)


def _commands_for(user):
    qs = ServiceCommand.objects.select_related("service", "requested_by", "approved_by")
    if _can_manage(user):
        return qs
    return qs.filter(requested_by=user)


def _authorizations_for(user):
    qs = LiveAuthorization.objects.select_related(
        "user", "strategy", "trading_account", "granted_by"
    )
    if _can_authorize(user):
        return qs
    return qs.filter(user=user)


def _paginate(request, qs, serializer_class):
    try:
        limit = min(max(int(request.query_params.get("limit", 50)), 1), 200)
    except (TypeError, ValueError):
        limit = 50
    try:
        offset = max(int(request.query_params.get("offset", 0)), 0)
    except (TypeError, ValueError):
        offset = 0
    total = qs.count()
    rows = qs[offset : offset + limit]
    return Response(
        {
            "count": total,
            "limit": limit,
            "offset": offset,
            "results": serializer_class(rows, many=True).data,
        }
    )


def _service_or_404(request, pk) -> ExternalService:
    return get_object_or_404(_services_for(request.user), pk=pk)


def _command_or_404(request, pk) -> ServiceCommand:
    return get_object_or_404(_commands_for(request.user), pk=pk)


def _as_validation(exc: Exception):
    raise ValidationError(str(exc))


# ------------------------------------------------------------------ services


class ExternalServiceListView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["integration.view"]

    def get(self, request):
        qs = _services_for(request.user)
        strategy = request.query_params.get("strategy")
        if strategy:
            qs = qs.filter(strategy__slug=strategy)
        return Response(ExternalServiceSerializer(qs, many=True).data)

    def post(self, request):
        if not _can_manage(request.user):
            raise PermissionDenied("Missing permission: integration.manage.")
        serializer = ExternalServiceCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        strategy = Strategy.objects.filter(slug=data["strategy"]).first()
        if strategy is None:
            raise ValidationError({"strategy": "Unknown strategy."})

        account = None
        if data.get("trading_account"):
            account = TradingAccount.objects.filter(
                pk=data["trading_account"], user=request.user
            ).first()
            if account is None:
                raise ValidationError({"trading_account": "Account not found."})

        policy = execution_mode_for(strategy)
        service = lifecycle.register_service(
            owner=request.user,
            strategy=strategy,
            name=data["name"],
            trading_account=account,
            execution_mode=policy.mode,
            host_ref=data.get("host_ref", ""),
            heartbeat_interval_seconds=data.get("heartbeat_interval_seconds", 30),
            adapter_version=data.get("adapter_version", ""),
        )
        return Response(
            ExternalServiceSerializer(service).data, status=status.HTTP_201_CREATED
        )


class ExternalServiceDetailView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["integration.view"]

    def get(self, request, pk):
        return Response(ExternalServiceSerializer(_service_or_404(request, pk)).data)


class ExternalServiceHealthView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["integration.view"]

    def get(self, request, pk):
        service = _service_or_404(request, pk)
        state = lifecycle.service_status(service)
        snapshot = (
            latest_accepted_snapshot(service.endpoint) if service.endpoint_id else None
        )
        open_issues = 0
        unprotected = 0
        if service.endpoint_id:
            open_issues = ReconciliationIssue.objects.filter(
                run__endpoint=service.endpoint, status="OPEN"
            ).count()
            unprotected = ExternalPosition.objects.filter(
                endpoint=service.endpoint,
                protection_state=ExternalPosition.ProtectionState.UNPROTECTED,
            ).count()

        warnings: list[str] = []
        if state["status"] == lifecycle.ServiceStatus.UNKNOWN:
            warnings.append("NO_HEARTBEAT")
        if snapshot is None:
            warnings.append("NO_SNAPSHOT")
        elif freshness(snapshot) == "STALE":
            warnings.append("SNAPSHOT_STALE")
        if unprotected:
            warnings.append("UNPROTECTED_POSITIONS")
        if open_issues:
            warnings.append("RECONCILIATION_ISSUES")

        return Response(
            {
                "service": str(service.pk),
                "derived_status": state["status"],
                "reason": state["reason"],
                "heartbeat": {
                    "last_at": state["last_heartbeat_at"],
                    "age_seconds": state["heartbeat_age_seconds"],
                    "expected_interval_seconds": state["expected_heartbeat_seconds"],
                    "sequence": state["heartbeat_sequence"],
                    "adapter_version": state["adapter_version"],
                },
                "reported_state": state["reported_state"],
                "snapshot": {
                    "available": snapshot is not None,
                    "captured_at": snapshot.captured_at.isoformat() if snapshot else None,
                    "sequence": snapshot.sequence if snapshot else None,
                    "freshness": freshness(snapshot),
                },
                "warnings": warnings,
                "command_dispatch_enabled": False,
                "live_authorized_for_request_user": bool(
                    service.trading_account_id
                    and has_usable_live_authorization(
                        request.user, service.strategy, service.trading_account
                    )
                ),
            }
        )


class ExternalServiceSnapshotView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["integration.view"]

    def get(self, request, pk):
        service = _service_or_404(request, pk)
        if service.endpoint_id is None:
            return Response(
                {
                    "available": False,
                    "reason": "No integration endpoint is linked to this service.",
                }
            )
        snapshot = latest_accepted_snapshot(service.endpoint)
        if snapshot is None:
            return Response(
                {
                    "available": False,
                    "reason": "No accepted snapshot has been ingested yet.",
                }
            )
        return Response(
            {
                "available": True,
                "snapshot_id": str(snapshot.snapshot_id),
                "sequence": snapshot.sequence,
                "schema_version": snapshot.schema_version,
                "captured_at": snapshot.captured_at.isoformat(),
                "received_at": snapshot.received_at.isoformat(),
                "trading_date": snapshot.trading_date.isoformat()
                if snapshot.trading_date
                else None,
                "freshness": freshness(snapshot),
                "positions": snapshot.positions.count(),
                "orders": service.endpoint.orders.filter(
                    position__last_snapshot=snapshot
                ).count(),
                "accepted": snapshot.accepted,
            }
        )


class ExternalServiceEventListView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["integration.view"]

    def get(self, request, pk):
        service = _service_or_404(request, pk)
        qs = service.lifecycle_events.select_related("actor")
        event_type = request.query_params.get("event_type")
        if event_type:
            qs = qs.filter(event_type=event_type)
        return _paginate(request, qs, ServiceLifecycleEventSerializer)


# ------------------------------------------------------------------ commands


class ServiceCommandListView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["integration.view"]
    throttle_classes = [IntegrationCommandThrottle]

    def get(self, request):
        qs = _commands_for(request.user)
        service = request.query_params.get("service")
        if service:
            qs = qs.filter(service_id=service)
        state_filter = request.query_params.get("state")
        if state_filter:
            qs = qs.filter(state=state_filter)
        action = request.query_params.get("action")
        if action:
            qs = qs.filter(action=action)
        return _paginate(request, qs, ServiceCommandSerializer)

    def post(self, request):
        serializer = ServiceCommandCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        service = get_object_or_404(_services_for(request.user), pk=data["service"])
        try:
            command, created = command_services.create_command(
                service=service,
                action=data["action"],
                user=request.user,
                idempotency_key=data.get("idempotency_key", ""),
                ttl_seconds=data.get("ttl_seconds", command_services.DEFAULT_TTL_SECONDS),
                reason=data.get("reason", ""),
            )
        except command_services.CommandForbidden as exc:
            raise PermissionDenied(str(exc))
        except command_services.CommandError as exc:
            _as_validation(exc)
        return Response(
            ServiceCommandSerializer(command).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class ServiceCommandDetailView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["integration.view"]

    def get(self, request, pk):
        return Response(ServiceCommandSerializer(_command_or_404(request, pk)).data)


class ServiceCommandApproveView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["integration.manage"]
    throttle_classes = [IntegrationCommandThrottle]

    def post(self, request, pk):
        command = _command_or_404(request, pk)
        serializer = CommandDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            command = command_services.approve_command(
                command=command,
                approver=request.user,
                reason=serializer.validated_data.get("reason", ""),
            )
        except command_services.CommandForbidden as exc:
            raise PermissionDenied(str(exc))
        except command_services.CommandError as exc:
            _as_validation(exc)
        return Response(ServiceCommandSerializer(command).data)


class ServiceCommandRejectView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["integration.manage"]
    throttle_classes = [IntegrationCommandThrottle]

    def post(self, request, pk):
        command = _command_or_404(request, pk)
        serializer = CommandDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = serializer.validated_data.get("reason", "")
        if not reason:
            raise ValidationError({"reason": "A rejection reason is required."})
        try:
            command = command_services.reject_command(
                command=command, actor=request.user, reason=reason
            )
        except command_services.CommandForbidden as exc:
            raise PermissionDenied(str(exc))
        except command_services.CommandError as exc:
            _as_validation(exc)
        return Response(ServiceCommandSerializer(command).data)


class ServiceCommandCancelView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["integration.view"]

    def post(self, request, pk):
        command = _command_or_404(request, pk)
        try:
            command = command_services.cancel_command(
                command=command, actor=request.user
            )
        except command_services.CommandForbidden as exc:
            raise PermissionDenied(str(exc))
        except command_services.CommandError as exc:
            _as_validation(exc)
        return Response(ServiceCommandSerializer(command).data)


# ------------------------------------------------------- trading accounts


class TradingAccountListView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["integration.view"]

    def get(self, request):
        qs = TradingAccount.objects.filter(user=request.user).prefetch_related(
            "strategies"
        )
        return Response(TradingAccountSerializer(qs, many=True).data)

    def post(self, request):
        if not _can_manage(request.user):
            raise PermissionDenied("Missing permission: integration.manage.")
        serializer = TradingAccountCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if TradingAccount.objects.filter(
            user=request.user, external_ref=data["external_ref"]
        ).exists():
            raise ValidationError(
                {"external_ref": "A trading account with this reference already exists."}
            )
        account = TradingAccount.objects.create(
            user=request.user,
            name=data["name"][:150],
            external_ref=data["external_ref"][:100],
            broker=data["broker"],
            environment=data["environment"],
        )
        slugs = data.get("strategies") or []
        if slugs:
            account.strategies.set(Strategy.objects.filter(slug__in=slugs))
        return Response(
            TradingAccountSerializer(account).data, status=status.HTTP_201_CREATED
        )


class LiveAuthorizationListView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["integration.view"]

    def get(self, request):
        qs = _authorizations_for(request.user)
        strategy = request.query_params.get("strategy")
        if strategy:
            qs = qs.filter(strategy__slug=strategy)
        return Response(LiveAuthorizationSerializer(qs, many=True).data)

    def post(self, request):
        serializer = LiveAuthorizationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        strategy = Strategy.objects.filter(slug=data["strategy"]).first()
        if strategy is None:
            raise ValidationError({"strategy": "Unknown strategy."})
        account = TradingAccount.objects.filter(
            pk=data["trading_account"], user=request.user
        ).first()
        if account is None:
            raise ValidationError({"trading_account": "Account not found."})
        try:
            authorization, created = request_live_authorization(
                user=request.user,
                strategy=strategy,
                trading_account=account,
                expires_at=data.get("expires_at"),
                reason=data.get("reason", ""),
            )
        except AuthorizationDenied as exc:
            raise PermissionDenied(str(exc))
        except AuthorizationError as exc:
            _as_validation(exc)
        return Response(
            LiveAuthorizationSerializer(authorization).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class LiveAuthorizationGrantView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["live.authorize"]

    def post(self, request, pk):
        authorization = get_object_or_404(LiveAuthorization, pk=pk)
        serializer = LiveAuthorizationGrantSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            authorization = grant_live_authorization(
                authorization=authorization,
                approver=request.user,
                expires_at=serializer.validated_data.get("expires_at"),
            )
        except AuthorizationDenied as exc:
            raise PermissionDenied(str(exc))
        except AuthorizationError as exc:
            _as_validation(exc)
        return Response(LiveAuthorizationSerializer(authorization).data)


class LiveAuthorizationRevokeView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["live.authorize"]

    def post(self, request, pk):
        authorization = get_object_or_404(LiveAuthorization, pk=pk)
        serializer = CommandDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            authorization = revoke_live_authorization(
                authorization=authorization,
                revoker=request.user,
                reason=serializer.validated_data.get("reason", ""),
            )
        except AuthorizationDenied as exc:
            raise PermissionDenied(str(exc))
        except AuthorizationError as exc:
            _as_validation(exc)
        return Response(LiveAuthorizationSerializer(authorization).data)


class ExecutionModeListView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["integration.view"]

    def get(self, request):
        for strategy in Strategy.objects.all():
            execution_mode_for(strategy)
        qs = StrategyExecutionMode.objects.select_related("strategy")
        return Response(StrategyExecutionModeSerializer(qs, many=True).data)


class ExecutionModeChangeView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["live.authorize"]

    def post(self, request, slug):
        strategy = get_object_or_404(Strategy, slug=slug)
        serializer = ExecutionModeChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            policy = set_strategy_mode(
                strategy=strategy,
                mode=serializer.validated_data["mode"],
                actor=request.user,
                reason=serializer.validated_data.get("reason", ""),
            )
        except AuthorizationError as exc:
            _as_validation(exc)
        return Response(StrategyExecutionModeSerializer(policy).data)


class StOperationalDatabaseView(APIView):
    """Read-only view of the ST Daily Touch operational database snapshot.

    The source file is never opened here; only the ShareMarket-owned snapshot is
    read, and only the daily entry-lock table is exposed.
    """

    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["integration.view"]

    def get(self, request):
        from .st_lock_db import database_status

        try:
            limit = min(max(int(request.query_params.get("limit", 200)), 1), 500)
        except (TypeError, ValueError):
            limit = 200
        return Response(database_status(include_rows=True, limit=limit))
