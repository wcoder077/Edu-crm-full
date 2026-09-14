from django.contrib import admin

from .models import Application


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("full_name", "phone", "course", "source", "status",
                    "assigned_to", "created_at")
    list_filter = ("status", "source", "course")
    list_editable = ("status", "assigned_to")
    search_fields = ("full_name", "phone")
    date_hierarchy = "created_at"
    autocomplete_fields = ("course", "assigned_to", "converted_student")
    actions = ["mark_contacted", "mark_rejected"]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("course", "assigned_to")

    @admin.action(description="Mark selected as contacted")
    def mark_contacted(self, request, queryset):
        updated = queryset.update(status=Application.Status.CONTACTED)
        self.message_user(request, f"{updated} applications marked as contacted.")

    @admin.action(description="Mark selected as rejected")
    def mark_rejected(self, request, queryset):
        updated = queryset.update(status=Application.Status.REJECTED)
        self.message_user(request, f"{updated} applications marked as rejected.")
