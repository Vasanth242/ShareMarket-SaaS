from django.contrib import admin

from .models import StrategyEntitlement, Subscription, SubscriptionPlan


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ("slug", "name", "price", "currency", "duration_days", "is_enabled")
    list_filter = ("is_enabled", "currency")
    search_fields = ("slug", "name")
    filter_horizontal = ("strategies",)


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "plan", "status", "start_at", "expires_at")
    list_filter = ("status", "plan")
    search_fields = ("user__email", "user__username")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(StrategyEntitlement)
class StrategyEntitlementAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "strategy", "status", "effective_from", "effective_until")
    list_filter = ("status", "strategy")
    search_fields = ("user__email", "strategy__slug")
    readonly_fields = ("id", "created_at", "updated_at")
