from decimal import Decimal

from django.db.models import DecimalField, F, OuterRef, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from rest_framework import serializers

from .models import Invoice, Payment

MONEY = DecimalField(max_digits=12, decimal_places=2)


def with_balance(queryset):
    """Adds `paid` and `debt` to an Invoice queryset.

    A correlated subquery rather than Sum("payments__amount") over a join.
    Two reasons:
      * a join-based Sum double-counts as soon as a second multi-valued join
        is added to the same queryset — a bug that appears later, silently;
      * the result is a plain column, so the caller can .aggregate() over it
        instead of summing in Python.
    """
    paid = Subquery(
        Payment.objects.filter(invoice=OuterRef("pk"))
        .values("invoice")
        .annotate(total=Sum("amount"))
        .values("total")[:1],
        output_field=MONEY,
    )
    return queryset.annotate(
        paid=Coalesce(paid, Value(Decimal("0")), output_field=MONEY)
    ).annotate(
        debt=F("amount") - F("discount") - F("paid")
    )


class InvoiceSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(
        source="enrollment.student.get_full_name", read_only=True
    )
    student_phone = serializers.CharField(
        source="enrollment.student.phone", read_only=True
    )
    group_name = serializers.CharField(source="enrollment.group.name", read_only=True)
    paid = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    debt = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id", "enrollment", "student_name", "student_phone", "group_name",
            "period", "amount", "discount", "due_date", "comment",
            "paid", "debt", "created_at",
        ]
        read_only_fields = ["created_at"]

    def validate(self, attrs):
        amount = attrs.get("amount", getattr(self.instance, "amount", None))
        discount = attrs.get("discount", getattr(self.instance, "discount", Decimal("0")))
        if amount is not None and discount is not None and discount > amount:
            raise serializers.ValidationError(
                {"discount": "Discount cannot exceed the invoice amount."}
            )
        return attrs


class PaymentSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(
        source="invoice.enrollment.student.get_full_name", read_only=True
    )
    received_by_name = serializers.CharField(
        source="received_by.get_full_name", read_only=True
    )

    class Meta:
        model = Payment
        fields = [
            "id", "invoice", "student_name", "amount", "paid_at", "method",
            "received_by", "received_by_name", "receipt_no", "comment",
        ]
        # Taken from request.user. If the client could set it, every receipt
        # in the system would be deniable.
        read_only_fields = ["received_by"]

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than zero.")
        return value

    def validate(self, attrs):
        invoice = attrs.get("invoice") or getattr(self.instance, "invoice", None)
        amount = attrs.get("amount", getattr(self.instance, "amount", None))
        if invoice is None or amount is None:
            return attrs

        balance = with_balance(Invoice.objects.filter(pk=invoice.pk)).first()
        remaining = balance.debt
        if self.instance is not None:
            remaining += self.instance.amount

        if amount > remaining:
            # Overpayment is refused rather than silently carried forward.
            # Money for next month belongs on next month's invoice, otherwise
            # the monthly totals stop adding up.
            raise serializers.ValidationError(
                {"amount": f"Amount exceeds the remaining balance ({remaining})."}
            )
        return attrs
