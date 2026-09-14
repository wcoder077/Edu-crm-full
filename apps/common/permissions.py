"""Role-based permission classes.

IMPORTANT: a permission class answers "may this request proceed?" for the
view and, optionally, for one object. It does NOT hide other people's rows
from a list endpoint. Scoping a teacher to their own groups is done in
`get_queryset()` (step 4) — filtering the queryset is the primary defence,
permissions are the second layer.
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsAdmin(BasePermission):
    message = "Only administrators may perform this action."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_admin)


class IsTeacher(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_teacher)


class IsStudent(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_student)


class IsAdminOrReadOnly(BasePermission):
    """Everyone signed in may read; only admins may write.

    Use for catalogue data (courses, groups) that teachers and students need
    to see but must never change.
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        return request.method in SAFE_METHODS or request.user.is_admin


class IsSelfOrAdmin(BasePermission):
    """Object-level: the object is the user themselves, or the caller is admin."""

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.is_admin:
            return True
        # `obj` is a User, or anything exposing a `student` / `user` field.
        owner = getattr(obj, "user", None) or getattr(obj, "student", None) or obj
        return owner == user
