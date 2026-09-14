"""Management commands — the parts that generate data on a schedule."""

import datetime
from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command

from apps.attendance.models import Lesson
from apps.payments.models import Invoice

pytestmark = pytest.mark.django_db


class TestGenerateLessons:
    def test_expands_the_weekly_schedule(self, group):
        call_command("generate_lessons", "--from", "2026-09-07", "--to", "2026-09-28",
                     stdout=StringIO())
        dates = list(Lesson.objects.order_by("date").values_list("date", flat=True))
        # Weekday 1 = Monday; September 2026 Mondays in range: 7, 14, 21, 28.
        assert dates == [datetime.date(2026, 9, d) for d in (7, 14, 21, 28)]

    def test_is_safe_to_run_twice(self, group):
        for _ in range(2):
            call_command("generate_lessons", "--from", "2026-09-07",
                         "--to", "2026-09-28", stdout=StringIO())
        assert Lesson.objects.count() == 4

    def test_never_starts_before_the_group_does(self, group):
        call_command("generate_lessons", "--from", "2026-08-01", "--to", "2026-09-14",
                     stdout=StringIO())
        assert Lesson.objects.order_by("date").first().date >= group.start_date


class TestGenerateInvoices:
    def test_bills_the_frozen_price(self, enrollment, course):
        course.default_monthly_fee = Decimal("9999999")
        course.save(update_fields=["default_monthly_fee"])
        call_command("generate_invoices", "--period", "2026-10", stdout=StringIO())
        assert Invoice.objects.get().amount == enrollment.monthly_fee

    def test_is_safe_to_run_twice(self, enrollment):
        for _ in range(2):
            call_command("generate_invoices", "--period", "2026-10", stdout=StringIO())
        assert Invoice.objects.count() == 1

    def test_skips_inactive_enrollments(self, enrollment):
        enrollment.status = "left"
        enrollment.save(update_fields=["status"])
        call_command("generate_invoices", "--period", "2026-10", stdout=StringIO())
        assert Invoice.objects.count() == 0

    def test_due_date_follows_the_setting(self, enrollment, settings):
        settings.INVOICE_DUE_DAYS = 5
        call_command("generate_invoices", "--period", "2026-10", stdout=StringIO())
        assert Invoice.objects.get().due_date == datetime.date(2026, 10, 6)
