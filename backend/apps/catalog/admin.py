from django.contrib import admin

from .models import Strategy


@admin.register(Strategy)
class StrategyAdmin(admin.ModelAdmin):
    list_display = ("slug", "name", "is_available", "updated_at")
    list_filter = ("is_available",)
    search_fields = ("slug", "name")
