"""Outbound messages to users.

The channel is pluggable through settings.NOTIFICATION_BACKEND so that the
call sites never change. Today that is Telegram; an SMS provider can be
added later as a second backend without touching a single caller.
"""

import logging

import httpx
from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)


class BaseNotificationBackend:
    def send(self, phone, text):
        """Deliver `text` to whoever owns `phone`. Returns True on success."""
        raise NotImplementedError


class ConsoleBackend(BaseNotificationBackend):
    """Development and tests: writes the message to the log.

    SECURITY: never select this in production. Reset codes would land in log
    files, which are usually far less protected than the database.
    """

    def send(self, phone, text):
        logger.warning("[message -> %s] %s", phone, text)
        return True


class TelegramBackend(BaseNotificationBackend):
    """Sends through the centre's Telegram bot.

    Only reaches users who have linked their account in the bot. An unlinked
    user simply receives nothing — the caller must not treat that as an error
    it can report, because "no such user" and "user not linked" must look
    identical from outside.
    """

    API = "https://api.telegram.org/bot{token}/sendMessage"

    def send(self, phone, text):
        from .models import User

        token = settings.TELEGRAM_BOT_TOKEN
        if not token:
            logger.error("TELEGRAM_BOT_TOKEN is not set; message dropped.")
            return False

        chat_id = (
            User.objects.filter(phone=phone, is_active=True)
            .values_list("telegram_chat_id", flat=True)
            .first()
        )
        if not chat_id:
            logger.info("No Telegram link for %s; message dropped.", phone)
            return False

        try:
            response = httpx.post(
                self.API.format(token=token),
                json={"chat_id": chat_id, "text": text},
                timeout=10,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            # A delivery failure must never break the request that triggered
            # it — the password-reset endpoint answers 202 either way.
            logger.error("Telegram delivery failed for %s: %s", phone, exc)
            return False
        return True


def send_message(phone, text):
    return import_string(settings.NOTIFICATION_BACKEND)().send(phone, text)
