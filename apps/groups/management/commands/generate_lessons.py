"""Turn a group's weekly plan into actual Lesson rows.

Lessons do not appear by themselves: GroupSchedule says "Mon/Wed/Fri 18:00",
and this command expands that into dated rows a teacher can mark. Run it
once per month, or whenever a new group starts.

    python manage.py generate_lessons --from 2026-10-01 --to 2026-10-31
    python manage.py generate_lessons --group PY-01 --to 2026-12-31
"""

import datetime

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.attendance.models import Lesson
from apps.groups.models import StudyGroup


def parse_date(value, label):
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        raise CommandError(f"--{label} must be YYYY-MM-DD, got {value!r}") from None


class Command(BaseCommand):
    help = "Create Lesson rows from each active group's weekly schedule."

    def add_arguments(self, parser):
        parser.add_argument("--from", dest="date_from", help="YYYY-MM-DD (default: today)")
        parser.add_argument("--to", dest="date_to", required=True, help="YYYY-MM-DD")
        parser.add_argument("--group", help="Limit to one group by name")
        parser.add_argument("--dry-run", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        start = (
            parse_date(options["date_from"], "from")
            if options["date_from"]
            else timezone.localdate()
        )
        end = parse_date(options["date_to"], "to")
        if end < start:
            raise CommandError("--to must not be earlier than --from")

        groups = StudyGroup.objects.filter(
            status=StudyGroup.Status.ACTIVE
        ).prefetch_related("schedule")
        if options["group"]:
            groups = groups.filter(name=options["group"])

        created = skipped = 0
        for group in groups:
            slots = {s.weekday: s for s in group.schedule.all()}
            if not slots:
                self.stdout.write(self.style.WARNING(f"{group.name}: no schedule, skipped"))
                continue

            day = max(start, group.start_date)
            last = min(end, group.end_date) if group.end_date else end

            while day <= last:
                # Python's Monday is 0; the model's Weekday is 1-based.
                slot = slots.get(day.isoweekday())
                if slot is not None:
                    _, made = Lesson.objects.get_or_create(
                        group=group,
                        date=day,
                        start_time=slot.start_time,
                    )
                    # get_or_create leans on the uniq_lesson_slot constraint,
                    # which is what makes re-running this command harmless.
                    created += made
                    skipped += not made
                day += datetime.timedelta(days=1)

        if options["dry_run"]:
            transaction.set_rollback(True)
            self.stdout.write(self.style.WARNING("dry run — nothing saved"))

        self.stdout.write(
            self.style.SUCCESS(f"{created} lessons created, {skipped} already existed")
        )
