import pytest

pytestmark = pytest.mark.django_db


def test_each_role_gets_its_own_shape(
    as_user, admin_user, teacher, student, enrollment, invoice
):
    admin_keys = set(as_user(admin_user).get("/api/v1/dashboard/").data)
    assert "debtors_total" in admin_keys and "new_applications" in admin_keys


def test_teacher_dashboard_has_no_money_figures(as_user, teacher, group, invoice):
    data = as_user(teacher).get("/api/v1/dashboard/").data
    assert "debtors_total" not in data
    assert "my_groups" in data


def test_student_dashboard_reports_only_own_debt(
    as_user, student, enrollment, invoice
):
    data = as_user(student).get("/api/v1/dashboard/").data
    assert set(data) == {
        "my_groups", "attendance_rate", "lessons_attended", "lessons_total", "debt",
    }
    assert str(data["debt"]) == "700000.00"


def test_dashboard_requires_authentication(api):
    assert api.get("/api/v1/dashboard/").status_code == 401


def test_health_is_public(api):
    r = api.get("/api/v1/health/")
    assert r.status_code == 200 and r.data == {"status": "ok"}
