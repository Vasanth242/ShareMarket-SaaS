from rest_framework import serializers

from .models import NotificationEvent


class NotificationEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationEvent
        fields = [
            "id",
            "event_type",
            "strategy_slug",
            "strategy_name",
            "trading_mode",
            "severity",
            "title",
            "body",
            "metadata",
            "is_read",
            "created_at",
        ]
        read_only_fields = fields
