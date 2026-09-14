from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.common.models import TimeStampedModel


class Lesson(TimeStampedModel):
    """One actual class meeting.

    Attendance hangs off a Lesson rather than off (group, date) directly,
    because a meeting has state of its own: it can be cancelled, moved to
    another date, or taught by a substitute. A (group, date) pair has
    nowhere to record any of that.
    """

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", _("Scheduled")
        HELD = "held", _("Held")
        CANCELLED = "cancelled", _("Cancelled")

    group = models.ForeignKey(
        "groups.StudyGroup", on_delete=models.CASCADE, related_name="lessons"
    )
    date = models.DateField(db_index=True)
    start_time = models.TimeField()
    topic = models.CharField(max_length=200, blank=True)

    # Who actually stood in front of the class. Null until the lesson happens.
    taught_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="lessons_taught",
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.SCHEDULED, db_index=True
    )
    cancel_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-date", "-start_time"]
        constraints = [
            # Generating the timetable twice must not duplicate lessons.
            models.UniqueConstraint(
                fields=["group", "date", "start_time"], name="uniq_lesson_slot"
            ),
        ]
        indexes = [
            # "This group's lessons in September" — the journal screen.
            models.Index(fields=["group", "date"], name="lesson_group_date_idx"),
        ]

    def __str__(self):
        return f"{self.group} — {self.date:%d.%m.%Y}"


class Attendance(TimeStampedModel):
    """One student's presence at one lesson."""

    class Status(models.TextChoices):
        PRESENT = "present", _("Present")
        ABSENT = "absent", _("Absent")
        LATE = "late", _("Late")
        # Fourth value beyond your three: "absent with a reason". Without it,
        # a sick student and a student who skipped look identical in reports.
        EXCUSED = "excused", _("Excused")

    lesson = models.ForeignKey(
        Lesson, on_delete=models.CASCADE, related_name="attendances"
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="attendances",
    )
    status = models.CharField(max_length=10, choices=Status.choices)
    note = models.CharField(max_length=200, blank=True)

    # Audit trail: attendance decides refunds and parent complaints, so the
    # record must say who entered it. SET_NULL keeps the record if the
    # teacher account is later removed.
    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendance_marked",
    )

    class Meta:
        ordering = ["lesson", "student"]
        constraints = [
            # One verdict per student per lesson. Without this, a double
            # submit from the frontend creates two contradictory rows.
            models.UniqueConstraint(
                fields=["lesson", "student"], name="uniq_attendance_per_lesson"
            ),
        ]
        indexes = [
            # "This student's attendance history" — the student dashboard.
            models.Index(fields=["student", "status"], name="att_student_status_idx"),
        ]

    def __str__(self):
        return f"{self.student} @ {self.lesson}: {self.get_status_display()}"
