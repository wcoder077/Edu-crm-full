from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.validators import phone_validator


class UserManager(BaseUserManager):
    """Manager for a User that logs in with a phone number, not a username."""

    # Lets migrations reference this manager (needed for data migrations
    # that create users, e.g. the seed in step 6).
    use_in_migrations = True

    def _create_user(self, phone, password, **extra_fields):
        if not phone:
            raise ValueError("Phone number is required.")
        user = self.model(phone=phone, **extra_fields)
        # set_password hashes with PBKDF2 + per-user salt.
        # NEVER assign user.password directly — that stores the raw string.
        user.set_password(password)
        user.full_clean(exclude=["password"])  # runs the phone validator
        user.save(using=self._db)
        return user

    def create_user(self, phone, password=None, **extra_fields):
        extra_fields.setdefault("role", User.Role.STUDENT)
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(phone, password, **extra_fields)

    def create_superuser(self, phone, password, **extra_fields):
        extra_fields.setdefault("role", User.Role.ADMIN)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        # Guard against `createsuperuser --is-staff=False` style mistakes.
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self._create_user(phone, password, **extra_fields)


class User(AbstractUser):
    """Single user table for all three roles.

    Why one table and not three (Admin/Teacher/Student)?
    Authentication, password reset and JWT all need exactly one identity
    table. Three tables would mean three login flows and a broken
    ForeignKey story (which table does Attendance.student point at?).
    """

    class Role(models.TextChoices):
        ADMIN = "admin", _("Admin")
        TEACHER = "teacher", _("Teacher")
        STUDENT = "student", _("Student")

    # Username is removed: a learning center identifies people by phone,
    # and a second "unique-ish" field is one more thing to keep in sync.
    username = None

    phone = models.CharField(
        _("phone number"),
        max_length=13,
        unique=True,
        validators=[phone_validator],
        help_text="Login identifier, format +998XXXXXXXXX.",
    )
    # Optional: many students have no email. Note this means email must NOT
    # be the password-reset channel for everyone — see step 3.
    email = models.EmailField(_("email address"), blank=True)

    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.STUDENT,
        db_index=True,  # every permission check filters on this column
    )
    birth_date = models.DateField(null=True, blank=True)
    # Students are often minors; the center needs a contact for the parent.
    parent_phone = models.CharField(
        max_length=13, blank=True, validators=[phone_validator]
    )
    # Set by the Telegram bot once the user shares their contact. Null means
    # "not reachable" — reset codes and reminders simply do not arrive.
    telegram_chat_id = models.BigIntegerField(
        null=True, blank=True, unique=True, db_index=True
    )
    updated_at = models.DateTimeField(auto_now=True)

    # What `login` asks for, instead of "username".
    USERNAME_FIELD = "phone"
    # Extra prompts for `manage.py createsuperuser` (password is always asked).
    REQUIRED_FIELDS = ["first_name", "last_name"]

    objects = UserManager()

    class Meta:
        ordering = ["first_name", "last_name"]
        indexes = [
            # Admin screens list "all active teachers", "all active students".
            models.Index(fields=["role", "is_active"], name="user_role_active_idx"),
        ]

    def __str__(self):
        return f"{self.get_full_name() or self.phone} ({self.get_role_display()})"

    # Convenience flags used by permission classes in step 3.
    @property
    def is_admin(self):
        return self.role == self.Role.ADMIN

    @property
    def is_teacher(self):
        return self.role == self.Role.TEACHER

    @property
    def is_student(self):
        return self.role == self.Role.STUDENT


class PasswordResetCode(models.Model):
    """A short-lived SMS code that authorises one password reset.

    Django's built-in reset flow is email + signed link. Most students here
    have no email, so the channel is SMS and the token is a 6-digit code —
    which is weak on its own, and therefore has to be defended by expiry,
    an attempt counter and throttling rather than by length.
    """

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="reset_codes"
    )
    # The code is HASHED, never stored in the clear: a database leak must not
    # hand the attacker a working reset for every pending request.
    code_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "used_at"], name="reset_user_used_idx"),
        ]

    def __str__(self):
        return f"reset for {self.user_id} ({self.created_at:%d.%m.%Y %H:%M})"
