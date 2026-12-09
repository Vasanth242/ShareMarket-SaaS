from __future__ import annotations

from rest_framework import serializers

from .models import BrokerConnection


class BrokerConnectionSerializer(serializers.ModelSerializer):
    broker_name = serializers.SerializerMethodField()
    is_simulated = serializers.SerializerMethodField()
    real_validation_implemented = serializers.SerializerMethodField()

    class Meta:
        model = BrokerConnection
        fields = [
            "id",
            "broker_id",
            "broker_name",
            "display_name",
            "status",
            "credential_status",
            "credential_hint",
            "last_validated_at",
            "metadata",
            "is_simulated",
            "real_validation_implemented",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def _adapter(self, obj):
        from .registry import get_broker_registry

        try:
            return get_broker_registry().get(obj.broker_id)
        except Exception:
            return None

    def get_broker_name(self, obj) -> str:
        adapter = self._adapter(obj)
        return adapter.metadata.name if adapter else obj.broker_id

    def get_is_simulated(self, obj) -> bool:
        adapter = self._adapter(obj)
        return bool(adapter and adapter.metadata.is_simulated)

    def get_real_validation_implemented(self, obj) -> bool:
        adapter = self._adapter(obj)
        return bool(adapter and adapter.metadata.is_operational)


class BrokerConnectionCreateSerializer(serializers.Serializer):
    broker_id = serializers.CharField()
    display_name = serializers.CharField(required=False, allow_blank=True, max_length=100)
    credentials = serializers.JSONField()
    metadata = serializers.JSONField(required=False, default=dict)

    def validate_credentials(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("credentials must be an object.")
        return value

    def validate_metadata(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("metadata must be an object.")
        return value


class BrokerConnectionUpdateSerializer(serializers.Serializer):
    display_name = serializers.CharField(required=False, allow_blank=True, max_length=100)
    credentials = serializers.JSONField(required=False)
    metadata = serializers.JSONField(required=False)

    def validate_credentials(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("credentials must be an object.")
        return value

    def validate_metadata(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("metadata must be an object.")
        return value
