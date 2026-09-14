from django.db.models import Count, Q
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from apps.common.mixins import RoleScopedQuerysetMixin
from apps.common.permissions import IsAdmin
from apps.groups.models import Enrollment

from .models import Attendance, Lesson
from .serializers import AttendanceBulkSerializer, AttendanceSerializer, LessonSerializer


class LessonViewSet(RoleScopedQuerysetMixin, ModelViewSet):
    serializer_class = LessonSerializer
    permission_classes = [IsAuthenticated]
    queryset = Lesson.objects.all()

    filterset_fields = ["group", "status", "date", "taught_by"]
    ordering_fields = ["date", "start_time"]
    ordering = ["-date", "-start_time"]

    def base_queryset(self):
        return (
            Lesson.objects.select_related("group", "group__course", "taught_by")
            .annotate(
                marked_count=Count("attendances", distinct=True),
                present_count=Count(
                    "attendances",
                    filter=Q(attendances__status=Attendance.Status.PRESENT),
                    distinct=True,
                ),
            )
        )

    def scope_for_teacher(self, qs):
        return qs.filter(group__teacher=self.request.user)

    def scope_for_student(self, qs):
        return qs.filter(
            group__enrollments__student=self.request.user,
            group__enrollments__status=Enrollment.Status.ACTIVE,
        ).distinct()

    def get_permissions(self):
        # Students may look at the timetable but never change it.
        if self.action in ("list", "retrieve", "attendance"):
            return [IsAuthenticated()]
        if self.request.user.is_authenticated and self.request.user.is_teacher:
            return [IsAuthenticated()]
        return [IsAdmin()]

    @action(detail=True, methods=["get", "post"], url_path="attendance")
    def attendance(self, request, pk=None):
        """GET the register for one lesson, POST the whole register at once.

        `get_object()` runs against the scoped queryset, so a teacher asking
        for another teacher's lesson gets 404 — not 403, which would confirm
        that the lesson exists.
        """
        lesson = self.get_object()

        if request.method == "GET":
            rows = Attendance.objects.filter(lesson=lesson).select_related("student")
            if request.user.is_student:
                rows = rows.filter(student=request.user)
            return Response(AttendanceSerializer(rows, many=True).data)

        if request.user.is_student:
            self.permission_denied(request, message="Students cannot mark attendance.")

        serializer = AttendanceBulkSerializer(
            data=request.data, context={"lesson": lesson, "request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        rows = Attendance.objects.filter(lesson=lesson).select_related("student")
        return Response(AttendanceSerializer(rows, many=True).data)


class AttendanceViewSet(RoleScopedQuerysetMixin, ModelViewSet):
    """Individual corrections and history. Bulk marking goes through the
    lesson action above."""

    serializer_class = AttendanceSerializer
    permission_classes = [IsAuthenticated]
    queryset = Attendance.objects.all()

    filterset_fields = ["lesson", "student", "status"]
    ordering_fields = ["created_at"]
    ordering = ["-created_at"]

    def base_queryset(self):
        return Attendance.objects.select_related("student", "lesson", "lesson__group")

    def scope_for_teacher(self, qs):
        return qs.filter(lesson__group__teacher=self.request.user)

    def scope_for_student(self, qs):
        # A student sees their OWN attendance only — never a classmate's.
        return qs.filter(student=self.request.user)

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        if self.request.user.is_authenticated and self.request.user.is_teacher:
            return [IsAuthenticated()]
        return [IsAdmin()]

    def perform_create(self, serializer):
        serializer.save(marked_by=self.request.user)

    def perform_update(self, serializer):
        serializer.save(marked_by=self.request.user)
