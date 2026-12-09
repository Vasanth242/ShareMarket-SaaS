from django.contrib import admin

from .models import BrokerConnection


@admin.register(BrokerConnection)
class BrokerConnectionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "broker_id", "display_name", "status", "credential_status")
    list_filter = ("broker_id", "status", "credential_status")
    search_fields = ("user__email", "display_name")
    # Never expose encrypted credentials in the admin form.
    exclude = ("credentials_enc",)
    readonly_fields = ("id", "credential_hint", "last_validated_at", "created_at", "updated_at")
