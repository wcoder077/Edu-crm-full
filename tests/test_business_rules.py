"""Rules that protect the data even when the caller is allowed to write."""

import datetime
from decimal import Decimal

import pytest

from apps.groups.models import Enrollment

pytestmark = pytest.mark.django_db


class TestRoleValidation:
    def test_student_cannot_be_made_a_teacher(self, as_user, admin_user, course, student):
        r = as_user(admin_user).post(
            "/api/v1/groups/",
            {"name": "PY-9", "course": course.id, "teacher": student.id,
             "start_date": "2026-10-01"}, format="json",
        )
        assert r.status_code == 400
        assert "not a teacher" in str(r.data["teacher"])

    def test_teacher_cannot_be_enrolled_as_student(
        self, as_user, admin_user, group, other_teacher
    ):
        r = as_user(admin_user).post(
            "/api/v1/enrollments/",
            {"student": other_teacher.id, "group": group.id,
             "joined_on": "2026-09-01"}, format="json",
        )
        assert r.status_code == 400


class TestFrozenPrice:
    def test_group_fee_is_copied_from_course(self, as_user, admin_user, course, teacher):
        r = as_user(admin_user).post(
            "/api/v1/groups/",
            {"name": "PY-9", "course": course.id, "teacher": teacher.id,
             "start_date": "2026-10-01"}, format="json",
        )
        assert r.status_code == 201
        assert Decimal(r.data["monthly_fee"]) == course.default_monthly_fee

    def test_enrollment_fee_comes_from_group_not_the_client(
        self, as_user, admin_user, group, student
    ):
        r = as_user(admin_user).post(
            "/api/v1/enrollments/",
            {"student": student.id, "group": group.id, "joined_on": "2026-09-01",
             "monthly_fee": "1"}, format="json",   # a discount nobody approved
        )
        assert r.status_code == 201
        assert Decimal(r.data["monthly_fee"]) == group.monthly_fee

    def test_raising_the_course_price_does_not_change_existing_debt(
        self, course, group, enrollment
    ):
        course.default_monthly_fee = Decimal("1500000")
        course.save(update_fields=["default_monthly_fee"])
        enrollment.refresh_from_db()
        group.refresh_from_db()
        assert enrollment.monthly_fee == Decimal("700000")
        assert group.monthly_fee == Decimal("700000")


class TestEnrollmentRules:
    def test_group_capacity_is_enforced(
        self, as_user, admin_user, group, student, other_student, enrollment
    ):
        from apps.users.models import User
        third = User.objects.create_user(
            phone="+998900000009", password="Str0ngPass!23",
            role=User.Role.STUDENT, first_name="Third", last_name="T",
        )
        Enrollment.objects.create(
            student=other_student, group=group, monthly_fee=group.monthly_fee,
            joined_on=datetime.date(2026, 9, 1),
        )  # group capacity is 2, now full
        r = as_user(admin_user).post(
            "/api/v1/enrollments/",
            {"student": third.id, "group": group.id, "joined_on": "2026-09-01"},
            format="json",
        )
        assert r.status_code == 400
        assert "full" in str(r.data["group"])

    def test_student_cannot_be_active_twice_in_one_group(
        self, as_user, admin_user, group, student, enrollment
    ):
        group.capacity = 10
        group.save(update_fields=["capacity"])
        r = as_user(admin_user).post(
            "/api/v1/enrollments/",
            {"student": student.id, "group": group.id, "joined_on": "2026-09-02"},
            format="json",
        )
        assert r.status_code == 400

    def test_student_may_rejoin_after_leaving(
        self, as_user, admin_user, group, student, enrollment
    ):
        """The partial unique constraint exists precisely for this case."""
        enrollment.status = Enrollment.Status.LEFT
        enrollment.left_on = datetime.date(2026, 9, 20)
        enrollment.save()
        r = as_user(admin_user).post(
            "/api/v1/enrollments/",
            {"student": student.id, "group": group.id, "joined_on": "2026-10-01"},
            format="json",
        )
        assert r.status_code == 201


class TestAttendance:
    def test_bulk_marking_sets_lesson_to_held(
        self, as_user, teacher, lesson, student, enrollment
    ):
        r = as_user(teacher).post(
            f"/api/v1/lessons/{lesson.id}/attendance/",
            {"entries": [{"student": student.id, "status": "present"}]}, format="json",
        )
        assert r.status_code == 200
        lesson.refresh_from_db()
        assert lesson.status == "held"
        assert lesson.taught_by_id == teacher.id

    def test_marked_by_is_taken_from_the_request_not_the_payload(
        self, as_user, teacher, lesson, student, enrollment
    ):
        from apps.attendance.models import Attendance
        as_user(teacher).post(
            f"/api/v1/lessons/{lesson.id}/attendance/",
            {"entries": [{"student": student.id, "status": "present"}]}, format="json",
        )
        assert Attendance.objects.get().marked_by_id == teacher.id

    def test_outsiders_cannot_be_marked(
        self, as_user, teacher, lesson, other_student, enrollment
    ):
        r = as_user(teacher).post(
            f"/api/v1/lessons/{lesson.id}/attendance/",
            {"entries": [{"student": other_student.id, "status": "present"}]},
            format="json",
        )
        assert r.status_code == 400

    def test_marking_twice_updates_rather_than_duplicates(
        self, as_user, teacher, lesson, student, enrollment
    ):
        from apps.attendance.models import Attendance
        client = as_user(teacher)
        url = f"/api/v1/lessons/{lesson.id}/attendance/"
        client.post(url, {"entries": [{"student": student.id, "status": "absent"}]},
                    format="json")
        client.post(url, {"entries": [{"student": student.id, "status": "present"}]},
                    format="json")
        assert Attendance.objects.count() == 1
        assert Attendance.objects.get().status == "present"


class TestPayments:
    def test_overpayment_is_refused(self, as_user, admin_user, invoice):
        r = as_user(admin_user).post(
            "/api/v1/payments/",
            {"invoice": invoice.id, "amount": "900000",
             "paid_at": "2026-09-04T10:00:00Z", "method": "cash"}, format="json",
        )
        assert r.status_code == 400

    def test_received_by_ignores_the_payload(self, as_user, admin_user, invoice, student):
        r = as_user(admin_user).post(
            "/api/v1/payments/",
            {"invoice": invoice.id, "amount": "300000",
             "paid_at": "2026-09-04T10:00:00Z", "method": "cash",
             "received_by": student.id}, format="json",
        )
        assert r.status_code == 201
        assert r.data["received_by"] == admin_user.id

    def test_payments_cannot_be_deleted(self, as_user, admin_user, invoice):
        r = as_user(admin_user).post(
            "/api/v1/payments/",
            {"invoice": invoice.id, "amount": "300000",
             "paid_at": "2026-09-04T10:00:00Z", "method": "cash"}, format="json",
        )
        assert as_user(admin_user).delete(
            f"/api/v1/payments/{r.data['id']}/"
        ).status_code == 405

    def test_debtors_reports_the_remaining_balance(self, as_user, admin_user, invoice):
        as_user(admin_user).post(
            "/api/v1/payments/",
            {"invoice": invoice.id, "amount": "300000",
             "paid_at": "2026-09-04T10:00:00Z", "method": "cash"}, format="json",
        )
        r = as_user(admin_user).get("/api/v1/invoices/debtors/")
        assert r.status_code == 200
        row = r.data["results"][0]
        assert Decimal(row["paid"]) == Decimal("300000")
        assert Decimal(row["debt"]) == Decimal("400000")
