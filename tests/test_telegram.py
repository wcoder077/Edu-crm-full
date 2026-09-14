"""Telegram linking and delivery.

The bot handlers are thin wrappers around apps.users.services, so the rules
are tested here without starting a bot or touching the network.
"""

import pytest

from apps.users.models import User
from apps.users.notifications import TelegramBackend
from apps.users.services import (
    link_telegram,
    normalize_phone,
    unlink_telegram,
    user_for_chat,
)

pytestmark = pytest.mark.django_db


class TestNormalizePhone:
    @pytest.mark.parametrize("raw", [
        "+998901234567",      # already canonical
        "998901234567",       # what Telegram sends — no plus
        "901234567",          # what people type
        "+998 90 123 45 67",  # spaced
        "(90) 123-45-67",     # punctuated
    ])
    def test_every_spelling_lands_on_one_form(self, raw):
        assert normalize_phone(raw) == "+998901234567"

    @pytest.mark.parametrize("raw", ["", None, "12345", "+7 900 123 45 67", "abc"])
    def test_rubbish_is_rejected(self, raw):
        assert normalize_phone(raw) is None


class TestLinking:
    def test_links_by_the_number_telegram_supplied(self, student):
        user = link_telegram("998900000004", 555001)
        assert user == student
        student.refresh_from_db()
        assert student.telegram_chat_id == 555001

    def test_unknown_number_returns_none(self, db):
        assert link_telegram("998999999999", 555002) is None

    def test_inactive_account_cannot_link(self, student):
        student.is_active = False
        student.save(update_fields=["is_active"])
        assert link_telegram(student.phone, 555003) is None

    def test_relinking_the_same_chat_moves_it(self, student, other_student):
        link_telegram(student.phone, 555004)
        link_telegram(other_student.phone, 555004)
        student.refresh_from_db()
        other_student.refresh_from_db()
        # A chat belongs to exactly one account.
        assert student.telegram_chat_id is None
        assert other_student.telegram_chat_id == 555004

    def test_linking_twice_is_harmless(self, student):
        link_telegram(student.phone, 555005)
        link_telegram(student.phone, 555005)
        assert User.objects.filter(telegram_chat_id=555005).count() == 1

    def test_unlink(self, student):
        link_telegram(student.phone, 555006)
        assert unlink_telegram(555006) is True
        assert unlink_telegram(555006) is False
        assert user_for_chat(555006) is None


class TestTelegramBackend:
    def test_sends_to_the_linked_chat(self, student, settings, monkeypatch):
        settings.TELEGRAM_BOT_TOKEN = "test-token"
        link_telegram(student.phone, 555007)

        sent = {}

        class FakeResponse:
            def raise_for_status(self):
                return None

        def fake_post(url, json, timeout):
            sent["url"] = url
            sent["json"] = json
            return FakeResponse()

        monkeypatch.setattr("apps.users.notifications.httpx.post", fake_post)
        assert TelegramBackend().send(student.phone, "kod: 123456") is True
        assert sent["json"] == {"chat_id": 555007, "text": "kod: 123456"}
        assert "test-token" in sent["url"]

    def test_unlinked_user_gets_nothing_and_does_not_raise(self, student, settings):
        settings.TELEGRAM_BOT_TOKEN = "test-token"
        assert TelegramBackend().send(student.phone, "kod") is False

    def test_missing_token_does_not_raise(self, student, settings):
        settings.TELEGRAM_BOT_TOKEN = ""
        assert TelegramBackend().send(student.phone, "kod") is False

    def test_network_failure_does_not_raise(self, student, settings, monkeypatch):
        """A dead Telegram must never break the password-reset request."""
        import httpx

        settings.TELEGRAM_BOT_TOKEN = "test-token"
        link_telegram(student.phone, 555008)

        def boom(url, json, timeout):
            raise httpx.ConnectError("down")

        monkeypatch.setattr("apps.users.notifications.httpx.post", boom)
        assert TelegramBackend().send(student.phone, "kod") is False


class TestResetThroughTelegram:
    def test_reset_endpoint_still_answers_202_when_delivery_fails(
        self, api, student, settings
    ):
        """Nothing about delivery may leak into the HTTP response."""
        settings.NOTIFICATION_BACKEND = "apps.users.notifications.TelegramBackend"
        settings.TELEGRAM_BOT_TOKEN = ""      # delivery will fail
        r = api.post("/api/v1/auth/password-reset/",
                     {"phone": student.phone}, format="json")
        assert r.status_code == 202

    def test_code_issued_in_the_bot_works_on_the_website(
        self, api, student, monkeypatch
    ):
        """The bot and the API must issue interchangeable codes."""
        from apps.users.services import issue_reset_code

        code = issue_reset_code(student)      # as the bot handler does
        r = api.post("/api/v1/auth/password-reset/confirm/",
                     {"phone": student.phone, "code": code,
                      "new_password": "BrandNew!2026"}, format="json")
        assert r.status_code == 204
