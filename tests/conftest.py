"""Shared fixtures.

One small, fully-wired centre: two teachers, three students, two groups —
enough that every "can A see B's data?" question has a real answer.
"""

import datetime
from decimal import Decimal

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.attendance.models import Lesson
from apps.courses.models import Course
from apps.groups.models import Enrollment, GroupSchedule, StudyGroup
from apps.payments.models import Invoice
from apps.users.models import User

PASSWORD = "Str0ngPass!23"


@pytest.fixture(autouse=True)
def clear_throttle_cache():
    """Throttles are cache-backed, so state leaks between tests without this."""
    cache.clear()
    yield
    cache.clear()


def make_user(phone, role, first_name):
    return User.objects.create_user(
        phone=phone, password=PASSWORD, role=role,
        first_name=first_name, last_name="Testov",
    )


@pytest.fixture
def admin_user(db):
    return make_user("+998900000001", User.Role.ADMIN, "Admin")


@pytest.fixture
def teacher(db):
    return make_user("+998900000002", User.Role.TEACHER, "Teacher")


@pytest.fixture
def other_teacher(db):
    return make_user("+998900000003", User.Role.TEACHER, "Other")


@pytest.fixture
def student(db):
    return make_user("+998900000004", User.Role.STUDENT, "Student")


@pytest.fixture
def other_student(db):
    return make_user("+998900000005", User.Role.STUDENT, "Outsider")


@pytest.fixture
def course(db):
    return Course.objects.create(
        name="Python", duration_months=6, lessons_per_week=3,
        default_monthly_fee=Decimal("700000"),
    )


@pytest.fixture
def group(course, teacher):
    g = StudyGroup.objects.create(
        name="PY-01", course=course, teacher=teacher,
        monthly_fee=course.default_monthly_fee,
        start_date=datetime.date(2026, 9, 1), status=StudyGroup.Status.ACTIVE,
        capacity=2,
    )
    GroupSchedule.objects.create(
        group=g, weekday=1,
        start_time=datetime.time(18, 0), end_time=datetime.time(19, 30),
    )
    return g


@pytest.fixture
def other_group(course, other_teacher):
    return StudyGroup.objects.create(
        name="PY-02", course=course, teacher=other_teacher,
        monthly_fee=course.default_monthly_fee,
        start_date=datetime.date(2026, 9, 1), status=StudyGroup.Status.ACTIVE,
    )


@pytest.fixture
def enrollment(group, student):
    return Enrollment.objects.create(
        student=student, group=group, monthly_fee=group.monthly_fee,
        joined_on=datetime.date(2026, 9, 1),
    )


@pytest.fixture
def other_enrollment(other_group, other_student):
    return Enrollment.objects.create(
        student=other_student, group=other_group,
        monthly_fee=other_group.monthly_fee, joined_on=datetime.date(2026, 9, 1),
    )


@pytest.fixture
def lesson(group):
    return Lesson.objects.create(
        group=group, date=datetime.date(2026, 9, 7), start_time=datetime.time(18, 0),
    )


@pytest.fixture
def invoice(enrollment):
    return Invoice.objects.create(
        enrollment=enrollment, period=datetime.date(2026, 9, 1),
        amount=Decimal("700000"), due_date=datetime.date(2026, 9, 5),
    )


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def as_user(api):
    """Returns a client authenticated as the given user."""

    def _login(user):
        response = api.post(
            "/api/v1/auth/login/",
            {"phone": user.phone, "password": PASSWORD}, format="json",
        )
        assert response.status_code == 200, response.data
        api.credentials(HTTP_AUTHORIZATION="Bearer " + response.data["access"])
        return api

    return _login
