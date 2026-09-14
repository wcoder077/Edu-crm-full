from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import PasswordResetCode, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    """Rebuilt from Django's UserAdmin because the login field changed.

    The parent class references `username` in every fieldset, so those have
    to be redeclared — otherwise the admin raises FieldError on load.
    """

    list_display = ("phone", "get_full_name", "role", "is_active", "date_joined")
    list_filter = ("role", "is_active", "is_staff")
    search_fields = ("phone", "first_name", "last_name", "email")
    ordering = ("first_name", "last_name")

    fieldsets = (
        (None, {"fields": ("phone", "password")}),
        (_("Personal info"), {
            "fields": ("first_name", "last_name", "email", "birth_date", "parent_phone")
        }),
        (_("Role"), {"fields": ("role",)}),
        (_("Permissions"), {
            "fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions"),
            "classes": ("collapse",),
        }),
        (_("Dates"), {"fields": ("last_login", "date_joined"), "classes": ("collapse",)}),
    )
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            # usable_password is Django's "set password later" toggle.
            "fields": ("phone", "first_name", "last_name", "role",
                       "usable_password", "password1", "password2"),
        }),
    )


@admin.register(PasswordResetCode)
class PasswordResetCodeAdmin(admin.ModelAdmin):
    """Read-only on purpose.

    The list shows WHEN a reset was requested, never the code — it is stored
    hashed and must stay unreadable even to a staff member with admin access.
    """

    list_display = ("user", "created_at", "expires_at", "attempts", "used_at")
    list_filter = ("used_at",)
    search_fields = ("user__phone",)
    readonly_fields = ("user", "code_hash", "created_at", "expires_at", "attempts", "used_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
