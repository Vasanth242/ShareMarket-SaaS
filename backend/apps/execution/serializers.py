from __future__ import annotations

from rest_framework import serializers

from .models import OrderIntent, PaperOrder, PaperOrderEvent


class OrderIntentSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderIntent
        fields = [
            "id",
            "instance",
            "strategy_slug",
            "instrument_id",
            "instrument_type",
            "side",
            "quantity",
            "order_type",
            "price",
            "trigger_price",
            "reference_price",
            "intent_type",
            "execution_mode",
            "idempotency_key",
            "status",
            "validation_errors",
            "risk_result",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class OrderIntentCreateSerializer(serializers.Serializer):
    instance = serializers.UUIDField(required=False, allow_null=True)
    strategy_slug = serializers.CharField(required=False, allow_blank=True)
    instrument_id = serializers.CharField()
    side = serializers.ChoiceField(choices=[c.value for c in OrderIntent.Side])
    quantity = serializers.DecimalField(max_digits=18, decimal_places=4)
    order_type = serializers.ChoiceField(choices=[c.value for c in OrderIntent.OrderType])
    price = serializers.DecimalField(max_digits=18, decimal_places=4, required=False, allow_null=True)
    trigger_price = serializers.DecimalField(max_digits=18, decimal_places=4, required=False, allow_null=True)
    intent_type = serializers.ChoiceField(choices=[c.value for c in OrderIntent.IntentType])
    execution_mode = serializers.ChoiceField(
        choices=[OrderIntent.ExecutionMode.PAPER], required=False, default="PAPER"
    )
    idempotency_key = serializers.CharField(max_length=128)

    def validate(self, attrs):
        if not attrs.get("instance") and not attrs.get("strategy_slug"):
            raise serializers.ValidationError(
                "Provide either instance or strategy_slug."
            )
        if attrs["order_type"] == OrderIntent.OrderType.LIMIT and not attrs.get("price"):
            raise serializers.ValidationError({"price": "LIMIT orders require a price."})
        if attrs["order_type"] == OrderIntent.OrderType.SL and not attrs.get("trigger_price"):
            raise serializers.ValidationError(
                {"trigger_price": "SL orders require a trigger_price."}
            )
        if attrs.get("quantity") is not None and attrs["quantity"] <= 0:
            raise serializers.ValidationError({"quantity": "Must be positive."})
        return attrs


class ExecuteIntentSerializer(serializers.Serializer):
    fill_model = serializers.ChoiceField(
        choices=["immediate_full", "partial", "no_fill"], required=False, default="immediate_full"
    )
    fill_price = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, allow_null=True
    )
    fill_quantity = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, allow_null=True
    )


class PaperOrderEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaperOrderEvent
        fields = ["status", "message", "created_at"]
        read_only_fields = fields


class PaperOrderSerializer(serializers.ModelSerializer):
    events = PaperOrderEventSerializer(many=True, read_only=True)
    strategy_slug = serializers.CharField(source="intent.strategy_slug", read_only=True)
    intent_type = serializers.CharField(source="intent.intent_type", read_only=True)
    instance_name = serializers.SerializerMethodField()

    def get_instance_name(self, obj):
        return obj.instance.name if obj.instance else None

    class Meta:
        model = PaperOrder
        fields = [
            "id",
            "intent",
            "strategy_slug",
            "intent_type",
            "instance",
            "instance_name",
            "instrument_id",
            "side",
            "quantity",
            "filled_quantity",
            "price",
            "order_type",
            "status",
            "fill_model",
            "mode",
            "events",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
