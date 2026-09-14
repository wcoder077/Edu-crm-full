import re

import pytest
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken

from apps.users.models import PasswordResetCode
from tests.conftest import PASSWORD

pytestmark = pytest.mark.django_db


def test_login_returns_tokens_and_user(api, student):
    r = api.post("/api/v1/auth/login/",
                 {"phone": student.phone, "password": PASSWORD}, format="json")
    assert r.status_code == 200
    assert set(r.data) == {"access", "refresh", "user"}
    assert r.data["user"]["role"] == "student"


def test_login_rejects_wrong_password(api, student):
    r = api.post("/api/v1/auth/login/",
                 {"phone": student.phone, "password": "nope"}, format="json")
    assert r.status_code == 401


def test_login_rejects_inactive_user(api, student):
    student.is_active = False
    student.save(update_fields=["is_active"])
    r = api.post("/api/v1/auth/login/",
                 {"phone": student.phone, "password": PASSWORD}, format="json")
    assert r.status_code == 401


def test_me_requires_authentication(api):
    assert api.get("/api/v1/auth/me/").status_code == 401


def test_user_cannot_promote_self_to_admin(as_user, student):
    client = as_user(student)
    r = client.patch("/api/v1/auth/me/",
                     {"role": "admin", "first_name": "Changed"}, format="json")
    student.refresh_from_db()
    assert r.status_code == 200
    assert student.role == "student"      # the security-relevant field held
    assert student.first_name == "Changed"  # the harmless one went through


def test_password_reset_does_not_reveal_whether_phone_exists(api, student):
    known = api.post("/api/v1/auth/password-reset/",
                     {"phone": student.phone}, format="json")
    unknown = api.post("/api/v1/auth/password-reset/",
                       {"phone": "+998999999999"}, format="json")
    assert known.status_code == unknown.status_code == 202
    assert known.data == unknown.data


def test_reset_code_is_never_stored_in_plain_text(api, student, monkeypatch):
    sent = {}
    monkeypatch.setattr("apps.users.serializers.send_message",
                        lambda phone, text: sent.update(code=re.search(r"\d{6}", text).group()))
    api.post("/api/v1/auth/password-reset/", {"phone": student.phone}, format="json")
    stored = PasswordResetCode.objects.get(user=student)
    assert sent["code"] not in stored.code_hash
    # Hashed with whatever hasher is configured — never the raw code.
    assert "$" in stored.code_hash


def test_full_reset_flow_invalidates_old_password_and_tokens(api, student, monkeypatch):
    old = api.post("/api/v1/auth/login/",
                   {"phone": student.phone, "password": PASSWORD}, format="json")
    assert old.status_code == 200

    sent = {}
    monkeypatch.setattr("apps.users.serializers.send_message",
                        lambda phone, text: sent.update(code=re.search(r"\d{6}", text).group()))
    api.post("/api/v1/auth/password-reset/", {"phone": student.phone}, format="json")

    r = api.post("/api/v1/auth/password-reset/confirm/",
                 {"phone": student.phone, "code": sent["code"],
                  "new_password": "BrandNew!2026"}, format="json")
    assert r.status_code == 204

    assert api.post("/api/v1/auth/login/",
                    {"phone": student.phone, "password": PASSWORD},
                    format="json").status_code == 401
    assert api.post("/api/v1/auth/login/",
                    {"phone": student.phone, "password": "BrandNew!2026"},
                    format="json").status_code == 200
    assert BlacklistedToken.objects.filter(token__user=student).exists()


def test_reset_code_cannot_be_reused(api, student, monkeypatch):
    sent = {}
    monkeypatch.setattr("apps.users.serializers.send_message",
                        lambda phone, text: sent.update(code=re.search(r"\d{6}", text).group()))
    api.post("/api/v1/auth/password-reset/", {"phone": student.phone}, format="json")
    body = {"phone": student.phone, "code": sent["code"], "new_password": "BrandNew!2026"}
    assert api.post("/api/v1/auth/password-reset/confirm/", body, format="json").status_code == 204
    body["new_password"] = "Another!2026x"
    assert api.post("/api/v1/auth/password-reset/confirm/", body, format="json").status_code == 400


def test_wrong_reset_code_is_counted(api, student, monkeypatch):
    monkeypatch.setattr("apps.users.serializers.send_message", lambda phone, text: None)
    api.post("/api/v1/auth/password-reset/", {"phone": student.phone}, format="json")
    api.post("/api/v1/auth/password-reset/confirm/",
             {"phone": student.phone, "code": "000000",
              "new_password": "Whatever!2026"}, format="json")
    assert PasswordResetCode.objects.get(user=student).attempts == 1


def test_logout_blacklists_refresh_token(as_user, student):
    client = as_user(student)
    login = client.post("/api/v1/auth/login/",
                        {"phone": student.phone, "password": PASSWORD}, format="json")
    refresh = login.data["refresh"]
    assert client.post("/api/v1/auth/logout/", {"refresh": refresh},
                       format="json").status_code == 204
    assert client.post("/api/v1/auth/refresh/", {"refresh": refresh},
                       format="json").status_code == 401
