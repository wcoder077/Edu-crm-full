from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _

from apps.common.models import TimeStampedModel
from apps.users.models import User


class StudyGroup(TimeStampedModel):
    """A concrete class: one course, one main teacher, one schedule.

    Named StudyGroup, not Group, so it never collides with
    django.contrib.auth.models.Group in imports.
    """

    class Status(models.TextChoices):
        PLANNED = "planned", _("Planned")
        ACTIVE = "active", _("Active")
        FINISHED = "finished", _("Finished")
        CANCELLED = "cancelled", _("Cancelled")

    name = models.CharField(max_length=80, unique=True)

    # PROTECT, not CASCADE: deleting a course must not silently erase every
    # group, lesson, attendance record and invoice hanging off it.
    course = models.ForeignKey(
        "courses.Course", on_delete=models.PROTECT, related_name="groups"
    )

    # The main teacher. Who actually taught a given lesson is recorded
    # separately on Lesson.taught_by, so substitutions stay truthful.
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="groups_taught",
        # limit_choices_to only filters dropdowns in admin/forms. It is NOT
        # a database rule — the API must validate the role itself (step 4).
        limit_choices_to={"role": User.Role.TEACHER},
    )

    # Frozen copy of Course.default_monthly_fee at the time the group opened.
    monthly_fee = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )

    room = models.CharField(max_length=40, blank=True)
    capacity = models.PositiveSmallIntegerField(
        default=15, validators=[MinValueValidator(1)]
    )

    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PLANNED, db_index=True
    )

    students = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        through="Enrollment",
        related_name="study_groups",
        blank=True,
    )

    class Meta:
        ordering = ["-start_date", "name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__isnull=True) | Q(end_date__gte=F("start_date")),
                name="group_end_after_start",
            ),
        ]
        indexes = [
            # "All active groups of this teacher" — the teacher dashboard query.
            models.Index(fields=["teacher", "status"], name="group_teacher_status_idx"),
        ]

    def __str__(self):
        return self.name


class GroupSchedule(models.Model):
    """One weekly slot. A group meeting Mon/Wed/Fri has three rows.

    A plain `schedule` text field ("Mon-Wed-Fri 18:00") would be unusable:
    you cannot generate lessons from it, detect a room clash, or answer
    "which groups are in room 3 on Tuesday?".
    """

    class Weekday(models.IntegerChoices):
        MONDAY = 1, _("Monday")
        TUESDAY = 2, _("Tuesday")
        WEDNESDAY = 3, _("Wednesday")
        THURSDAY = 4, _("Thursday")
        FRIDAY = 5, _("Friday")
        SATURDAY = 6, _("Saturday")
        SUNDAY = 7, _("Sunday")

    group = models.ForeignKey(
        StudyGroup, on_delete=models.CASCADE, related_name="schedule"
    )
    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        ordering = ["weekday", "start_time"]
        constraints = [
            models.UniqueConstraint(
                fields=["group", "weekday", "start_time"],
                name="uniq_group_weekday_slot",
            ),
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")),
                name="schedule_end_after_start",
            ),
        ]

    def __str__(self):
        return f"{self.group} — {self.get_weekday_display()} {self.start_time:%H:%M}"


class Enrollment(TimeStampedModel):
    """The through-model linking a student to a group.

    This is where the price is frozen. Everything money-related points here,
    not at Course, so a price rise never rewrites old debts.
    """

    class Status(models.TextChoices):
        ACTIVE = "active", _("Active")
        PAUSED = "paused", _("Paused")
        LEFT = "left", _("Left")
        GRADUATED = "graduated", _("Graduated")

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="enrollments",
        limit_choices_to={"role": User.Role.STUDENT},
    )
    group = models.ForeignKey(
        StudyGroup, on_delete=models.PROTECT, related_name="enrollments"
    )

    # Copied from StudyGroup.monthly_fee when the row is created.
    monthly_fee = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )

    joined_on = models.DateField()
    left_on = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.ACTIVE, db_index=True
    )

    class Meta:
        ordering = ["-joined_on"]
        constraints = [
            # A student may sit in a group only once *at a time*. The partial
            # condition still allows re-joining a group they once left.
            models.UniqueConstraint(
                fields=["student", "group"],
                condition=Q(status="active"),
                name="uniq_active_enrollment",
            ),
            models.CheckConstraint(
                condition=Q(left_on__isnull=True) | Q(left_on__gte=F("joined_on")),
                name="enrollment_left_after_joined",
            ),
        ]

    def __str__(self):
        return f"{self.student} → {self.group}"
