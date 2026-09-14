from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.common.models import TimeStampedModel


class Invoice(TimeStampedModel):
    """What a student OWES for one month of one enrollment.

    Why a separate table instead of computing debt on the fly from
    "months since joining x monthly_fee"?
      * discounts, free months and mid-month joins become one editable row
        instead of special cases scattered through the code;
      * the debt figure stays reproducible — re-running a report next year
        gives the same number;
      * "who owes money" becomes one indexed query, not a Python loop.
    """

    enrollment = models.ForeignKey(
        "groups.Enrollment", on_delete=models.PROTECT, related_name="invoices"
    )
    # Always the 1st of the billed month, e.g. 2026-09-01 for September.
    period = models.DateField(help_text="First day of the billed month.")
    amount = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )
    discount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    due_date = models.DateField(db_index=True)
    comment = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-period"]
        constraints = [
            # Billing the same month twice is the classic CRM bug.
            models.UniqueConstraint(
                fields=["enrollment", "period"], name="uniq_invoice_per_period"
            ),
            models.CheckConstraint(
                condition=Q(discount__lte=models.F("amount")),
                name="discount_not_above_amount",
            ),
        ]

    def __str__(self):
        return f"{self.enrollment} — {self.period:%m.%Y}"


class Payment(TimeStampedModel):
    """Money actually received. Append-only in spirit: never edit, never delete.

    A payment is attached to an Invoice, not straight to a student, so every
    som received has a month and a group it answers for.
    """

    class Method(models.TextChoices):
        CASH = "cash", _("Cash")
        CARD = "card", _("Card")
        TRANSFER = "transfer", _("Bank transfer")

    invoice = models.ForeignKey(
        Invoice, on_delete=models.PROTECT, related_name="payments"
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    paid_at = models.DateTimeField(db_index=True)
    method = models.CharField(max_length=10, choices=Method.choices)

    # Who took the money. PROTECT: a cashier account cannot be deleted while
    # receipts carry their name.
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="payments_received",
    )
    receipt_no = models.CharField(max_length=40, blank=True)
    comment = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-paid_at"]
        constraints = [
            # A zero or negative "payment" is a correction, and corrections
            # belong in their own flow — not hidden inside this table.
            models.CheckConstraint(
                condition=Q(amount__gt=0), name="payment_amount_positive"
            ),
        ]
        indexes = [
            models.Index(fields=["invoice", "paid_at"], name="pay_invoice_date_idx"),
        ]

    def __str__(self):
        return f"{self.amount} — {self.invoice}"
