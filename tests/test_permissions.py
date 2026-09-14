"""The permission matrix: who may see and change what.

These are the tests that matter most. Every one of them describes a way the
system could leak data if a queryset or a permission class were changed
carelessly.
"""

import pytest

pytestmark = pytest.mark.django_db


class TestQuerysetScoping:
    def test_admin_sees_every_group(self, as_user, admin_user, group, other_group):
        r = as_user(admin_user).get("/api/v1/groups/")
        assert {g["name"] for g in r.data["results"]} == {"PY-01", "PY-02"}

    def test_teacher_sees_only_own_groups(self, as_user, teacher, group, other_group):
        r = as_user(teacher).get("/api/v1/groups/")
        assert [g["name"] for g in r.data["results"]] == ["PY-01"]

    def test_student_sees_only_enrolled_groups(
        self, as_user, student, enrollment, other_group
    ):
        r = as_user(student).get("/api/v1/groups/")
        assert [g["name"] for g in r.data["results"]] == ["PY-01"]

    def test_student_sees_only_own_attendance(
        self, as_user, student, other_student, enrollment, lesson, teacher, group
    ):
        import datetime

        from apps.attendance.models import Attendance
        from apps.groups.models import Enrollment
        Enrollment.objects.create(
            student=other_student, group=group, monthly_fee=group.monthly_fee,
            joined_on=datetime.date(2026, 9, 1),
        )
        for user in (student, other_student):
            Attendance.objects.create(lesson=lesson, student=user, status="present")

        r = as_user(student).get("/api/v1/attendance/")
        assert r.data["count"] == 1
        assert r.data["results"][0]["student"] == student.id


class TestCrossTenantAccessReturns404:
    """404, not 403 — a 403 would confirm the object exists."""

    def test_teacher_cannot_open_another_teachers_group(
        self, as_user, other_teacher, group
    ):
        assert as_user(other_teacher).get(f"/api/v1/groups/{group.id}/").status_code == 404

    def test_student_cannot_open_unenrolled_group(
        self, as_user, student, enrollment, other_group
    ):
        assert as_user(student).get(f"/api/v1/groups/{other_group.id}/").status_code == 404

    def test_teacher_cannot_mark_another_teachers_lesson(
        self, as_user, other_teacher, lesson, student, enrollment
    ):
        r = as_user(other_teacher).post(
            f"/api/v1/lessons/{lesson.id}/attendance/",
            {"entries": [{"student": student.id, "status": "present"}]}, format="json",
        )
        assert r.status_code == 404


class TestWritePermissions:
    def test_teacher_cannot_create_course(self, as_user, teacher):
        r = as_user(teacher).post(
            "/api/v1/courses/",
            {"name": "X", "duration_months": 1, "default_monthly_fee": "1"}, format="json",
        )
        assert r.status_code == 403

    def test_teacher_cannot_enrol_students(self, as_user, teacher, group, student):
        r = as_user(teacher).post(
            "/api/v1/enrollments/",
            {"student": student.id, "group": group.id, "joined_on": "2026-09-01"},
            format="json",
        )
        assert r.status_code == 403

    def test_teacher_cannot_list_users(self, as_user, teacher):
        assert as_user(teacher).get("/api/v1/users/").status_code == 403

    def test_student_cannot_create_group(self, as_user, student):
        assert as_user(student).post("/api/v1/groups/", {"name": "X"},
                                     format="json").status_code == 403

    def test_student_cannot_mark_attendance(
        self, as_user, student, enrollment, lesson
    ):
        r = as_user(student).post(
            f"/api/v1/lessons/{lesson.id}/attendance/",
            {"entries": [{"student": student.id, "status": "present"}]}, format="json",
        )
        assert r.status_code == 403

    def test_everyone_signed_in_may_read_courses(self, as_user, student, course):
        assert as_user(student).get("/api/v1/courses/").status_code == 200


class TestMoneyIsolation:
    def test_teacher_sees_no_invoices(self, as_user, teacher, invoice):
        assert as_user(teacher).get("/api/v1/invoices/").data["count"] == 0

    def test_student_sees_no_other_students_invoices(
        self, as_user, other_student, other_enrollment, invoice
    ):
        assert as_user(other_student).get("/api/v1/invoices/").data["count"] == 0

    def test_student_sees_own_invoice(self, as_user, student, invoice):
        assert as_user(student).get("/api/v1/invoices/").data["count"] == 1

    def test_student_cannot_record_a_payment(self, as_user, student, invoice):
        r = as_user(student).post(
            "/api/v1/payments/",
            {"invoice": invoice.id, "amount": "1000",
             "paid_at": "2026-09-04T10:00:00Z", "method": "cash"}, format="json",
        )
        assert r.status_code == 403


class TestApplications:
    def test_anonymous_may_submit(self, api, course):
        r = api.post("/api/v1/applications/",
                     {"full_name": "Yangi", "phone": "+998911112233",
                      "course": course.id, "source": "instagram"}, format="json")
        assert r.status_code == 201

    def test_response_exposes_only_the_id(self, api, course):
        r = api.post("/api/v1/applications/",
                     {"full_name": "Yangi", "phone": "+998911112233",
                      "course": course.id}, format="json")
        assert set(r.data) == {"id"}

    def test_anonymous_cannot_list(self, api):
        assert api.get("/api/v1/applications/").status_code == 401

    def test_teacher_cannot_list(self, as_user, teacher):
        assert as_user(teacher).get("/api/v1/applications/").status_code == 403

    def test_admin_can_list(self, as_user, admin_user):
        assert as_user(admin_user).get("/api/v1/applications/").status_code == 200
