from rest_framework.permissions import AllowAny
from rest_framework.viewsets import ModelViewSet

from apps.common.permissions import IsAdmin

from .models import Application
from .serializers import ApplicationCreateSerializer, ApplicationSerializer


class ApplicationViewSet(ModelViewSet):
    """The only endpoint an anonymous visitor may write to.

    Create is open and throttled; everything else is admin-only. Teachers and
    students have no business here at all.
    """

    queryset = Application.objects.select_related("course", "assigned_to")

    filterset_fields = ["status", "source", "course", "assigned_to"]
    search_fields = ["full_name", "phone"]
    ordering_fields = ["created_at", "status"]
    ordering = ["-created_at"]

    def get_permissions(self):
        if self.action == "create":
            return [AllowAny()]
        return [IsAdmin()]

    def get_throttles(self):
        # Only the public action is throttled by scope; admins working through
        # the funnel are not.
        self.throttle_scope = "application" if self.action == "create" else None
        return super().get_throttles()

    def get_serializer_class(self):
        if self.action == "create":
            return ApplicationCreateSerializer
        return ApplicationSerializer
