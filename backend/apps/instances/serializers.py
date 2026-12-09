from __future__ import annotations

from rest_framework import serializers

from .models import StrategyInstance, StrategyInstanceState


class StrategyInstanceSerializer(serializers.ModelSerializer):
    strategy_slug = serializers.CharField(source="strategy.slug", read_only=True)
    strategy_name = serializers.CharField(source="strategy.name", read_only=True)

    class Meta:
        model = StrategyInstance
        fields = [
            "id",
            "name",
            "strategy_slug",
            "strategy_name",
            "plugin_id",
            "plugin_version",
            "config",
            "execution_mode",
            "status",
            "health",
            "health_message",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class StrategyInstanceCreateSerializer(serializers.Serializer):
    strategy_slug = serializers.CharField()
    name = serializers.CharField(max_length=150)
    config = serializers.JSONField(required=False)
    execution_mode = serializers.ChoiceField(
        choices=[StrategyInstance.ExecutionMode.PAPER], required=False, default="PAPER"
    )

    def validate_config(self, value):
        if value is not None and not isinstance(value, dict):
            raise serializers.ValidationError("config must be an object.")
        return value


class StrategyInstanceUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    config = serializers.JSONField(required=False)

    def validate_config(self, value):
        if value is not None and not isinstance(value, dict):
            raise serializers.ValidationError("config must be an object.")
        return value


class StrategyInstanceStateSerializer(serializers.ModelSerializer):
    class Meta:
        model = StrategyInstanceState
        fields = ["namespace", "key", "value", "version", "updated_at"]
        read_only_fields = fields


class StatePutSerializer(serializers.Serializer):
    value = serializers.JSONField()
    expected_version = serializers.IntegerField(required=False, min_value=0)
