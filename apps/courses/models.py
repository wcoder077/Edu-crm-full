from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.models import TimeStampedModel


class Course(TimeStampedModel):
    """The catalogue entry: what the center teaches, at what list price."""

    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)

    duration_months = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)]
    )
    lessons_per_week = models.PositiveSmallIntegerField(
        default=3, validators=[MinValueValidator(1)]
    )

    # NOTE THE NAME: this is the *current list price*, a starting value only.
    # It is copied into StudyGroup.monthly_fee and then into
    # Enrollment.monthly_fee. Raising it here never changes what an
    # already-enrolled student owes. See the ER notes for why.
    default_monthly_fee = models.DecimalField(
        _("default monthly fee"),
        max_digits=12,          # up to 9 999 999 999.99 UZS
        decimal_places=2,       # DecimalField, never FloatField, for money
        validators=[MinValueValidator(0)],
    )

    is_active = models.BooleanField(
        default=True,
        help_text="Inactive courses stay in history but accept no new groups.",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
