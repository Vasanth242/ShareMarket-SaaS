from rest_framework import serializers

from apps.execution.models import OrderIntent

from .models import RiskConfiguration, RiskDecision


class RiskConfigurationSerializer(serializers.ModelSerializer):
    class Meta:
        model = RiskConfiguration
        fields = [
            "is_enabled",
            "max_order_value",
            "max_quantity",
            "max_open_positions",
            "max_daily_loss",
            "max_gross_exposure",
            "max_orders_per_minute",
            "allowed_instrument_types",
            "updated_at",
        ]
        read_only_fields = ["updated_at"]


class RiskDecisionSerializer(serializers.ModelSerializer):
    strategy_slug = serializers.SerializerMethodField()
    instance_name = serializers.SerializerMethodField()

    def _intent(self, obj):
        cached = getattr(obj, "_intent_meta", None)
        if cached is not None:
            return cached
        meta = None
        if obj.intent_id:
            meta = (
                OrderIntent.objects.filter(pk=obj.intent_id)
                .values("strategy_slug", "instance__name")
                .first()
            )
        obj._intent_meta = meta
        return meta

    def get_strategy_slug(self, obj):
        meta = self._intent(obj)
        return meta["strategy_slug"] if meta else None

    def get_instance_name(self, obj):
        meta = self._intent(obj)
        return meta["instance__name"] if meta else None

    class Meta:
        model = RiskDecision
        fields = [
            "id",
            "intent_id",
            "instance_id",
            "strategy_slug",
            "instance_name",
            "approved",
            "code",
            "reasons",
            "snapshot",
            "created_at",
        ]
        read_only_fields = fields
