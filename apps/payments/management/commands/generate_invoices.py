"""Raise this month's invoice for every active enrollment.

Debt in this system is a recorded fact, not a calculation — so something has
to record it. Run this on the 1st of each month (cron / Task Scheduler):

    python manage.py generate_invoices                 # current month
    python manage.py generate_invoices --period 2026-10
    python manage.py generate_invoices --dry-run
"""

import datetime

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.groups.models import Enrollment
from apps.payments.models import Invoice


class Command(BaseCommand):
    help = "Create monthly invoices for active enrollments."

    def add_arguments(self, parser):
        parser.add_argument("--period", help="YYYY-MM (default: current month)")
        parser.add_argument("--dry-run", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        if options["period"]:
            try:
                year, month = (int(p) for p in options["period"].split("-"))
                period = datetime.date(year, month, 1)
            except (ValueError, TypeError):
                raise CommandError("--period must be YYYY-MM") from None
        else:
            period = timezone.localdate().replace(day=1)

        due = period + datetime.timedelta(days=settings.INVOICE_DUE_DAYS)

        enrollments = Enrollment.objects.filter(
            status=Enrollment.Status.ACTIVE
        ).select_related("student", "group")

        created = skipped = 0
        for enrollment in enrollments:
            # A student who joined mid-month is still billed the full month;
            # any proration is entered by hand as a discount on the invoice.
            if enrollment.joined_on > period.replace(day=28) + datetime.timedelta(days=4):
                continue
            _, made = Invoice.objects.get_or_create(
                enrollment=enrollment,
                period=period,
                defaults={
                    # The FROZEN price, not the course or group price.
                    "amount": enrollment.monthly_fee,
                    "due_date": due,
                },
            )
            created += made
            skipped += not made

        if options["dry_run"]:
            transaction.set_rollback(True)
            self.stdout.write(self.style.WARNING("dry run — nothing saved"))

        self.stdout.write(
            self.style.SUCCESS(
                f"{period:%m.%Y}: {created} invoices created, {skipped} already existed"
            )
        )
