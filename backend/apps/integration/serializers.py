"""Serializers for the integration control plane.

Read models only expose safe fields. Raw snapshot payloads, diagnostics, host
paths and any credential material are never serialized.
"""
from __future__ import annotations

from rest_framework import serializers

from apps.catalog.models import Strategy

from .models import (
    ExternalService,
    LiveAuthorization,
    ServiceCommand,
    ServiceHeartbeat,
    ServiceLifecycleEvent,
    StrategyExecutionMode,
    TradingAccount,
)


class TradingAccountSerializer(serializers.ModelSerializer):
    strategies = serializers.SlugRelatedField(
        many=True, slug_field="slug", read_only=True
    )

    class Meta:
        model = TradingAccount
        fields = (
            "id",
            "name",
            "external_ref",
            "broker",
            "environment",
            "is_active",
            "strategies",
            "created_at",
            "updated_at",
        )


class TradingAccountCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    external_ref = serializers.CharField(max_length=100)
    broker = serializers.ChoiceField(
        choices=TradingAccount.Broker.choices, default=TradingAccount.Broker.ZERODHA
    )
    environment = serializers.ChoiceField(
        choices=TradingAccount.Environment.choices,
        default=TradingAccount.Environment.PAPER,
    )
    strategies = serializers.ListField(
        child=serializers.SlugField(max_length=100), required=False, default=list
    )

    def validate_strategies(self, value):
        if not value:
            return []
        found = set(
            Strategy.objects.filter(slug__in=value).values_list("slug", flat=True)
        )
        missing = sorted(set(value) - found)
        if missing:
            raise serializers.ValidationError(
                f"Unknown strategy slug(s): {', '.join(missing)}."
            )
        return value


class StrategyExecutionModeSerializer(serializers.ModelSerializer):
    strategy = serializers.SlugRelatedField(slug_field="slug", read_only=True)

    class Meta:
        model = StrategyExecutionMode
        fields = (
            "id",
            "strategy",
            "mode",
            "supports_live",
            "execution_location",
            "reason",
            "updated_at",
        )


class ExecutionModeChangeSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(choices=StrategyExecutionMode.Mode.choices)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True)


class LiveAuthorizationSerializer(serializers.ModelSerializer):
    strategy = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    trading_account = serializers.SlugRelatedField(
        slug_field="external_ref", read_only=True
    )
    user_email = serializers.EmailField(source="user.email", read_only=True)
    granted_by_email = serializers.EmailField(
        source="granted_by.email", read_only=True, default=None
    )
    effective_status = serializers.SerializerMethodField()

    def get_effective_status(self, obj) -> str:
        return obj.effective_status()

    class Meta:
        model = LiveAuthorization
        fields = (
            "id",
            "user_email",
            "strategy",
            "trading_account",
            "status",
            "effective_status",
            "granted_by_email",
            "granted_at",
            "expires_at",
            "revoked_at",
            "reason",
            "created_at",
        )
        read_only_fields = fields


class LiveAuthorizationRequestSerializer(serializers.Serializer):
    strategy = serializers.SlugField(max_length=100)
    trading_account = serializers.UUIDField()
    expires_at = serializers.DateTimeField(required=False)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True)


class LiveAuthorizationGrantSerializer(serializers.Serializer):
    expires_at = serializers.DateTimeField(required=False)


class ServiceHeartbeatSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceHeartbeat
        fields = (
            "sequence",
            "captured_at",
            "received_at",
            "health",
            "adapter_version",
        )
        read_only_fields = fields


class ServiceLifecycleEventSerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(source="actor.email", read_only=True, default=None)

    class Meta:
        model = ServiceLifecycleEvent
        fields = (
            "id",
            "event_type",
            "actor_email",
            "occurred_at",
            "result",
            "correlation_id",
            "error_summary",
        )
        read_only_fields = fields


class ExternalServiceSerializer(serializers.ModelSerializer):
    strategy = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    strategy_name = serializers.CharField(source="strategy.name", read_only=True)
    trading_account_ref = serializers.CharField(
        source="trading_account.external_ref", read_only=True, default=None
    )

    class Meta:
        model = ExternalService
        fields = (
            "id",
            "name",
            "strategy",
            "strategy_name",
            "execution_mode",
            "host_ref",
            "heartbeat_interval_seconds",
            "adapter_version",
            "is_enabled",
            "reported_state",
            "trading_account_ref",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class ExternalServiceCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    strategy = serializers.SlugField(max_length=100)
    trading_account = serializers.UUIDField(required=False, allow_null=True)
    host_ref = serializers.CharField(
        max_length=100, required=False, allow_blank=True, default=""
    )
    heartbeat_interval_seconds = serializers.IntegerField(
        min_value=5, max_value=3600, required=False, default=30
    )
    adapter_version = serializers.CharField(
        max_length=32, required=False, allow_blank=True, default=""
    )


class ServiceCommandSerializer(serializers.ModelSerializer):
    service_name = serializers.CharField(source="service.name", read_only=True)
    requested_by_email = serializers.EmailField(
        source="requested_by.email", read_only=True
    )
    approved_by_email = serializers.EmailField(
        source="approved_by.email", read_only=True, default=None
    )

    class Meta:
        model = ServiceCommand
        fields = (
            "id",
            "service",
            "service_name",
            "action",
            "state",
            "requested_by_email",
            "requested_at",
            "expires_at",
            "approved_by_email",
            "approved_at",
            "completed_at",
            "reason",
            "rejected_reason",
            "correlation_id",
            "error_summary",
        )
        read_only_fields = fields


class ServiceCommandCreateSerializer(serializers.Serializer):
    service = serializers.UUIDField()
    action = serializers.ChoiceField(choices=ServiceCommand.Action.choices)
    idempotency_key = serializers.CharField(
        max_length=64, required=False, allow_blank=True, default=""
    )
    ttl_seconds = serializers.IntegerField(required=False, min_value=60, max_value=3600)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True)


class CommandDecisionSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True)
