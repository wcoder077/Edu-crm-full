"""Shared ViewSet behaviour."""

from rest_framework.exceptions import PermissionDenied


class RoleScopedQuerysetMixin:
    """Builds the visible queryset from the caller's role.

    Subclasses implement `scope_for_admin`, `scope_for_teacher` and
    `scope_for_student` on the base queryset. This is the PRIMARY access
    control for list endpoints: a row that is not in the queryset cannot be
    listed, retrieved, updated or deleted, whatever the URL says.
    """

    def base_queryset(self):
        return self.queryset

    def scope_for_admin(self, qs):
        return qs

    def scope_for_teacher(self, qs):
        return qs.none()

    def scope_for_student(self, qs):
        return qs.none()

    def get_queryset(self):
        user = self.request.user
        qs = self.base_queryset()
        if user.is_admin:
            return self.scope_for_admin(qs)
        if user.is_teacher:
            return self.scope_for_teacher(qs)
        if user.is_student:
            return self.scope_for_student(qs)
        raise PermissionDenied("Unknown role.")
