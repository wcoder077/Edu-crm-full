from decimal import Decimal

from django.db.models import Count, DecimalField, F, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, PolymorphicProxySerializer, extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.applications.models import Application
from apps.attendance.models import Attendance, Lesson
from apps.groups.models import Enrollment, StudyGroup
from apps.payments.models import Invoice
from apps.payments.serializers import with_balance
from apps.users.models import User

from .serializers import (
    AdminDashboardSerializer,
    StudentDashboardSerializer,
    TeacherDashboardSerializer,
)

MONEY = DecimalField(max_digits=14, decimal_places=2)
ZERO = Value(Decimal("0"))


def _sum(queryset, field):
    return queryset.aggregate(t=Coalesce(Sum(field), ZERO, output_field=MONEY))["t"]


@extend_schema(
    responses=PolymorphicProxySerializer(
        component_name="Dashboard",
        resource_type_field_name=None,
        serializers=[
            AdminDashboardSerializer,
            TeacherDashboardSerializer,
            StudentDashboardSerializer,
        ],
    ),
)
class DashboardView(APIView):
    """One endpoint, three shapes — whichever the caller's role can see.

    Deliberately not three URLs: the frontend then cannot request someone
    else's dashboard by guessing a path, and the role check lives in one place.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        today = timezone.localdate()

        if user.is_admin:
            return Response(self._admin(today))
        if user.is_teacher:
            return Response(self._teacher(user, today))
        return Response(self._student(user))

    def _admin(self, today):
        period = today.replace(day=1)
        invoices = Invoice.objects.filter(period=period)
        overdue = with_balance(Invoice.objects.all()).filter(
            due_date__lt=today, debt__gt=0
        )
        # aggregate(), not sum(... for i in ...): the Python version loads
        # every overdue invoice into memory just to add up one column.
        overdue_totals = overdue.aggregate(
            count=Count("id"),
            total=Coalesce(Sum("debt"), ZERO, output_field=MONEY),
        )
        lessons_today = Lesson.objects.filter(date=today)

        data = {
            "active_students": Enrollment.objects.filter(
                status=Enrollment.Status.ACTIVE
            ).values("student").distinct().count(),
            "active_groups": StudyGroup.objects.filter(
                status=StudyGroup.Status.ACTIVE
            ).count(),
            "active_teachers": User.objects.filter(
                role=User.Role.TEACHER, is_active=True
            ).count(),
            "period": period,
            "billed": _sum(invoices, F("amount") - F("discount")),
            "collected": _sum(invoices, "payments__amount"),
            "debtors_count": overdue_totals["count"],
            "debtors_total": overdue_totals["total"],
            "new_applications": Application.objects.filter(
                status=Application.Status.NEW
            ).count(),
            "lessons_today": lessons_today.count(),
            "lessons_unmarked_today": lessons_today.filter(
                status=Lesson.Status.SCHEDULED
            ).count(),
        }
        return AdminDashboardSerializer(data).data

    def _teacher(self, user, today):
        groups = StudyGroup.objects.filter(
            teacher=user, status=StudyGroup.Status.ACTIVE
        )
        lessons_today = Lesson.objects.filter(group__teacher=user, date=today)
        marks = Attendance.objects.filter(lesson__group__teacher=user)
        total = marks.count()
        present = marks.filter(
            status__in=[Attendance.Status.PRESENT, Attendance.Status.LATE]
        ).count()

        data = {
            "my_groups": groups.count(),
            "my_students": Enrollment.objects.filter(
                group__in=groups, status=Enrollment.Status.ACTIVE
            ).values("student").distinct().count(),
            "lessons_today": lessons_today.count(),
            "lessons_unmarked_today": lessons_today.filter(
                status=Lesson.Status.SCHEDULED
            ).count(),
            "average_attendance": round(present / total * 100, 1) if total else 0.0,
        }
        return TeacherDashboardSerializer(data).data

    def _student(self, user):
        marks = Attendance.objects.filter(student=user)
        total = marks.count()
        attended = marks.filter(
            status__in=[Attendance.Status.PRESENT, Attendance.Status.LATE]
        ).count()
        debt_total = (
            with_balance(Invoice.objects.filter(enrollment__student=user))
            .filter(debt__gt=0)
            .aggregate(total=Coalesce(Sum("debt"), ZERO, output_field=MONEY))["total"]
        )

        data = {
            "my_groups": Enrollment.objects.filter(
                student=user, status=Enrollment.Status.ACTIVE
            ).count(),
            "attendance_rate": round(attended / total * 100, 1) if total else 0.0,
            "lessons_attended": attended,
            "lessons_total": total,
            "debt": debt_total,
        }
        return StudentDashboardSerializer(data).data


@extend_schema(responses={200: OpenApiResponse(description='{"status": "ok"}')})
class HealthView(APIView):
    """Unauthenticated liveness probe for the load balancer."""

    permission_classes = []
    authentication_classes = []

    def get(self, request):
        return Response({"status": "ok"})
