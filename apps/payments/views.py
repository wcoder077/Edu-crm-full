from django.utils import timezone
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from apps.common.mixins import RoleScopedQuerysetMixin
from apps.common.permissions import IsAdmin

from .models import Invoice, Payment
from .serializers import InvoiceSerializer, PaymentSerializer, with_balance


class InvoiceViewSet(RoleScopedQuerysetMixin, ModelViewSet):
    serializer_class = InvoiceSerializer
    queryset = Invoice.objects.all()

    filterset_fields = ["enrollment", "period", "enrollment__group"]
    ordering_fields = ["period", "due_date", "amount"]
    ordering = ["-period"]

    def get_permissions(self):
        if self.action in ("list", "retrieve", "debtors"):
            return [IsAuthenticated()]
        return [IsAdmin()]

    def base_queryset(self):
        return with_balance(
            Invoice.objects.select_related(
                "enrollment__student", "enrollment__group"
            )
        )

    def scope_for_student(self, qs):
        return qs.filter(enrollment__student=self.request.user)

    # Teachers get nothing here: the mixin's default is .none(). Salary and
    # fees are not a teacher's business, and the empty queryset says so
    # without needing a permission class.

    @action(detail=False, methods=["get"])
    def debtors(self, request):
        """Overdue invoices that are not fully paid, largest debt first."""
        qs = (
            self.get_queryset()
            .filter(due_date__lt=timezone.localdate(), debt__gt=0)
            .order_by("-debt")
        )
        page = self.paginate_queryset(qs)
        serializer = self.get_serializer(page if page is not None else qs, many=True)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)


class PaymentViewSet(RoleScopedQuerysetMixin, ModelViewSet):
    serializer_class = PaymentSerializer
    queryset = Payment.objects.all()

    filterset_fields = ["invoice", "method", "received_by"]
    ordering_fields = ["paid_at", "amount"]
    ordering = ["-paid_at"]

    # No destroy: a received payment is corrected by an adjusting entry,
    # never by deleting the record.
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsAdmin()]

    def base_queryset(self):
        return Payment.objects.select_related(
            "invoice__enrollment__student", "received_by"
        )

    def scope_for_student(self, qs):
        return qs.filter(invoice__enrollment__student=self.request.user)

    def perform_create(self, serializer):
        serializer.save(received_by=self.request.user)
