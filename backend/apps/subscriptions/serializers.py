from __future__ import annotations

from rest_framework import serializers

from apps.catalog.models import Strategy

from .entitlements import Status, compute_status
from .models import StrategyEntitlement, Subscription, SubscriptionPlan


class StrategyRefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Strategy
        fields = ["slug", "name", "is_available"]


class PlanSerializer(serializers.ModelSerializer):
    strategies = StrategyRefSerializer(many=True, read_only=True)
    price = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = SubscriptionPlan
        fields = [
            "id",
            "slug",
            "name",
            "description",
            "duration_days",
            "price",
            "currency",
            "is_enabled",
            "strategies",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class PlanAdminSerializer(serializers.ModelSerializer):
    strategies = serializers.SlugRelatedField(
        many=True,
        slug_field="slug",
        queryset=Strategy.objects.all(),
        required=False,
    )
    price = serializers.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        model = SubscriptionPlan
        fields = [
            "id",
            "slug",
            "name",
            "description",
            "duration_days",
            "price",
            "currency",
            "is_enabled",
            "strategies",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class EntitlementSerializer(serializers.ModelSerializer):
    strategy = StrategyRefSerializer(read_only=True)
    status = serializers.SerializerMethodField()
    stored_status = serializers.CharField(source="status", read_only=True)
    is_valid = serializers.SerializerMethodField()
    subscription_id = serializers.UUIDField(source="subscription.id", read_only=True)

    class Meta:
        model = StrategyEntitlement
        fields = [
            "id",
            "strategy",
            "status",
            "stored_status",
            "is_valid",
            "effective_from",
            "effective_until",
            "subscription_id",
        ]
        read_only_fields = fields

    def get_status(self, obj) -> str:
        return compute_status(obj)

    def get_is_valid(self, obj) -> bool:
        return compute_status(obj) == Status.ACTIVE


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = PlanSerializer(read_only=True)
    status = serializers.SerializerMethodField()
    stored_status = serializers.CharField(source="status", read_only=True)
    is_valid = serializers.SerializerMethodField()
    entitlements = serializers.SerializerMethodField()
    user_id = serializers.IntegerField(source="user.id", read_only=True)
    user_email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = Subscription
        fields = [
            "id",
            "user_id",
            "user_email",
            "plan",
            "status",
            "stored_status",
            "is_valid",
            "start_at",
            "expires_at",
            "created_at",
            "entitlements",
        ]
        read_only_fields = fields

    def get_status(self, obj) -> str:
        return obj.effective_status()

    def get_is_valid(self, obj) -> bool:
        return obj.is_currently_active()

    def get_entitlements(self, obj) -> list:
        qs = obj.entitlements.select_related("strategy").order_by("strategy__name")
        return EntitlementSerializer(qs, many=True).data


class SubscriptionCreateSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    plan_id = serializers.UUIDField()
    start_at = serializers.DateTimeField(required=False)
    expires_at = serializers.DateTimeField(required=False)
    status = serializers.ChoiceField(
        choices=[Subscription.Status.PENDING, Subscription.Status.ACTIVE],
        required=False,
        default=Subscription.Status.ACTIVE,
    )


class SubscriptionRenewSerializer(serializers.Serializer):
    expires_at = serializers.DateTimeField(required=False)
    extend_days = serializers.IntegerField(required=False, min_value=1, max_value=3650)

    def validate(self, attrs):
        if attrs.get("expires_at") is None and attrs.get("extend_days") is None:
            raise serializers.ValidationError("Provide expires_at or extend_days.")
        return attrs


class SubscriptionActivateSerializer(serializers.Serializer):
    expires_at = serializers.DateTimeField(required=False)
