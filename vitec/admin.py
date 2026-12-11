from django.contrib import admin, messages
from .models import *

admin.site.register(Instrument)
admin.site.register(Institution)
admin.site.register(Pipette)
admin.site.register(RPM)
admin.site.register(Temperature)
admin.site.register(Microscope)
admin.site.register(Timer)
admin.site.register(ThermoRPM)
admin.site.register(Airflow)
admin.site.register(Balance)
admin.site.register(Refrigeration)
admin.site.register(PHMeter)
admin.site.register(Other)
admin.site.register(Service_Order)


@admin.register(DropdownOption)
class DropdownOptionAdmin(admin.ModelAdmin):
    """Fix typos and remove unused options. Options used by an instrument are locked:
    renaming or deleting them would leave those instruments with a value that isn't
    in the dropdown."""
    list_display = ("value", "list_key", "usage_count", "created_by", "created_at")
    list_filter = ("list_key",)
    search_fields = ("value",)
    ordering = ("list_key", "value")
    readonly_fields = ("created_by", "created_at")

    @admin.display(description="instruments using it")
    def usage_count(self, obj):
        return obj.usage_count()

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.usage_count():
            return ("list_key", "value", *self.readonly_fields)
        return self.readonly_fields

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.usage_count():
            return False
        return super().has_delete_permission(request, obj)

    def get_actions(self, request):
        # The bulk "delete selected" action would skip the in-use check above.
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(LabelToken)
class LabelTokenAdmin(admin.ModelAdmin):
    """Create one token per computer running the label listener. The token is shown
    once, right after saving; untick Active to revoke it."""
    list_display = ("name", "is_active", "last_used_at", "created_by", "created_at")
    list_filter = ("is_active",)
    readonly_fields = ("created_by", "created_at", "last_used_at")

    def get_fields(self, request, obj=None):
        if obj is None:
            return ("name",)
        return ("name", "is_active", "created_by", "created_at", "last_used_at")

    def save_model(self, request, obj, form, change):
        if not change:
            token = obj.set_new_token()
            obj.created_by = request.user
            super().save_model(request, obj, form, change)
            self.message_user(
                request,
                f"Token for \"{obj.name}\" (copy it now, it won't be shown again): {token}",
                level=messages.WARNING,
            )
            return
        super().save_model(request, obj, form, change)

