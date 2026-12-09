from rest_framework import serializers

from .models import AuditRecord


class AuditRecordSerializer(serializers.ModelSerializer):
    actor_id = serializers.IntegerField(source="actor.id", read_only=True, allow_null=True)
    user_id = serializers.IntegerField(source="user.id", read_only=True, allow_null=True)

    class Meta:
        model = AuditRecord
        fields = [
            "id",
            "actor_id",
            "user_id",
            "event",
            "resource_type",
            "resource_id",
            "correlation_id",
            "outcome",
            "reason",
            "metadata",
            "created_at",
        ]
        read_only_fields = fields
