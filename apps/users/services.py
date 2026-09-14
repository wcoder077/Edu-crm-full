"""Logic shared by the HTTP API and the Telegram bot.

Both entry points must issue reset codes the same way, so the code lives
here rather than inside a serializer or a bot handler.
"""

import logging
import re
import secrets

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.utils import timezone

from .models import PasswordResetCode, User

logger = logging.getLogger(__name__)


def normalize_phone(raw):
    """Bring any spelling of an Uzbek mobile number to +998XXXXXXXXX.

    Telegram hands over "998901234567" (no plus); people type
    "+998 90 123 45 67" or "901234567". One canonical shape in the database
    is what keeps a single person from becoming two accounts.

    Returns None when the input cannot be a valid number.
    """
    if not raw:
        return None
    digits = re.sub(r"\D", "", str(raw))
    if len(digits) == 9:
        digits = "998" + digits
    if len(digits) == 12 and digits.startswith("998"):
        return "+" + digits
    return None


def issue_reset_code(user):
    """Create a fresh reset code for `user` and return it in plain text.

    The caller delivers it; only the hash is stored. Any earlier unused code
    is invalidated, so a second request always cancels the first.
    """
    PasswordResetCode.objects.filter(user=user, used_at__isnull=True).update(
        used_at=timezone.now()
    )

    length = settings.PASSWORD_RESET_CODE_LENGTH
    # secrets, not random: this value guards an account.
    code = str(secrets.randbelow(10 ** length)).zfill(length)

    PasswordResetCode.objects.create(
        user=user,
        code_hash=make_password(code),
        expires_at=timezone.now() + settings.PASSWORD_RESET_CODE_TTL,
    )
    return code


def link_telegram(raw_phone, chat_id):
    """Attach a Telegram chat to the account that owns `raw_phone`.

    Returns the User on success, None when the number is unknown — the bot
    answers the same way either way, so the bot cannot be used to test which
    numbers have accounts.

    SECURITY: the caller must have verified that the phone came from
    Telegram's own contact card of the SENDER (see the bot handler). A
    self-typed number would let anyone claim someone else's account.
    """
    phone = normalize_phone(raw_phone)
    if phone is None:
        return None

    user = User.objects.filter(phone=phone, is_active=True).first()
    if user is None:
        return None

    # One chat belongs to one account. If this chat was linked elsewhere
    # (a phone changed hands, a shared device), release the old link first.
    User.objects.filter(telegram_chat_id=chat_id).exclude(pk=user.pk).update(
        telegram_chat_id=None
    )

    if user.telegram_chat_id != chat_id:
        user.telegram_chat_id = chat_id
        user.save(update_fields=["telegram_chat_id", "updated_at"])
        logger.info("Telegram linked for user %s", user.pk)

    return user


def unlink_telegram(chat_id):
    """Detach a chat. Returns True when something was actually unlinked."""
    return User.objects.filter(telegram_chat_id=chat_id).update(
        telegram_chat_id=None
    ) > 0


def user_for_chat(chat_id):
    return User.objects.filter(telegram_chat_id=chat_id, is_active=True).first()
