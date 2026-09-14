from django.db.models import Count, Q
from rest_framework.permissions import IsAuthenticated
from rest_framework.viewsets import ModelViewSet

from apps.common.mixins import RoleScopedQuerysetMixin
from apps.common.permissions import IsAdmin, IsAdminOrReadOnly

from .models import Enrollment, StudyGroup
from .serializers import (
    EnrollmentSerializer,
    StudyGroupListSerializer,
    StudyGroupWriteSerializer,
)


class StudyGroupViewSet(RoleScopedQuerysetMixin, ModelViewSet):
    permission_classes = [IsAdminOrReadOnly]
    queryset = StudyGroup.objects.all()

    filterset_fields = ["course", "teacher", "status"]
    search_fields = ["name", "room"]
    ordering_fields = ["name", "start_date", "monthly_fee"]
    ordering = ["-start_date"]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return StudyGroupWriteSerializer
        return StudyGroupListSerializer

    def base_queryset(self):
        # select_related/prefetch_related here, not in the serializer: without
        # them a 20-row page fires 60+ extra queries.
        return (
            StudyGroup.objects.select_related("course", "teacher")
            .prefetch_related("schedule")
            .annotate(
                students_count=Count(
                    "enrollments",
                    filter=Q(enrollments__status=Enrollment.Status.ACTIVE),
                    distinct=True,
                )
            )
        )

    def scope_for_teacher(self, qs):
        return qs.filter(teacher=self.request.user)

    def scope_for_student(self, qs):
        return qs.filter(
            enrollments__student=self.request.user,
            enrollments__status=Enrollment.Status.ACTIVE,
        ).distinct()


class EnrollmentViewSet(RoleScopedQuerysetMixin, ModelViewSet):
    serializer_class = EnrollmentSerializer
    queryset = Enrollment.objects.all()

    filterset_fields = ["group", "student", "status"]
    ordering_fields = ["joined_on"]
    ordering = ["-joined_on"]

    def get_permissions(self):
        # Reading is role-scoped below; writing is admin-only. A teacher must
        # not be able to add or remove students from their own group.
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsAdmin()]

    def base_queryset(self):
        return Enrollment.objects.select_related(
            "student", "group", "group__course"
        )

    def scope_for_teacher(self, qs):
        return qs.filter(group__teacher=self.request.user)

    def scope_for_student(self, qs):
        return qs.filter(student=self.request.user)
