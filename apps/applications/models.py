from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.models import TimeStampedModel
from apps.common.validators import phone_validator


class Application(TimeStampedModel):
    """A lead submitted from the public website.

    SECURITY: this is the only model an anonymous visitor may create.
    The create endpoint must be throttled and must return nothing but an id
    (step 4) — otherwise the form doubles as a way to enumerate the CRM.
    """

    class Status(models.TextChoices):
        NEW = "new", _("New")
        CONTACTED = "contacted", _("Contacted")
        TRIAL = "trial", _("Trial lesson")
        ENROLLED = "enrolled", _("Enrolled")
        REJECTED = "rejected", _("Rejected")

    class Source(models.TextChoices):
        WEBSITE = "website", _("Website")
        INSTAGRAM = "instagram", _("Instagram")
        TELEGRAM = "telegram", _("Telegram")
        REFERRAL = "referral", _("Referral")
        WALK_IN = "walk_in", _("Walk-in")

    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=13, validators=[phone_validator])

    # SET_NULL: deleting a course from the catalogue must not delete the
    # history of people who asked about it.
    course = models.ForeignKey(
        "courses.Course",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="applications",
    )
    source = models.CharField(
        max_length=12, choices=Source.choices, default=Source.WEBSITE
    )
    comment = models.TextField(blank=True)

    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.NEW, db_index=True
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="applications_assigned",
    )
    # Filled in when the lead becomes a real student — closes the loop
    # "where did this student come from?".
    converted_student = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="source_application",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            # The admin funnel board: new leads first, oldest at the bottom.
            models.Index(fields=["status", "created_at"], name="app_status_created_idx"),
            models.Index(fields=["phone"], name="app_phone_idx"),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.get_status_display()})"
