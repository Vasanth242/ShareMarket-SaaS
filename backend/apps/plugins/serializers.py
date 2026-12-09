from __future__ import annotations

from rest_framework import serializers


class ConfigValidationSerializer(serializers.Serializer):
    config = serializers.JSONField()

    def validate_config(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("config must be a JSON object.")
        return value
