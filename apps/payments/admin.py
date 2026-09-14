from django.contrib import admin
from django.db.models import DecimalField, F, Sum, Value
from django.db.models.functions import Coalesce

from .models import Invoice, Payment

MONEY = DecimalField(max_digits=12, decimal_places=2)


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    readonly_fields = ("received_by",)
    # Financial records are never removed from the admin either.
    can_delete = False


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("student", "group", "period", "amount", "discount",
                    "paid_total", "debt_total", "due_date")
    list_filter = ("period", "enrollment__group")
    search_fields = ("enrollment__student__first_name",
                     "enrollment__student__last_name",
                     "enrollment__student__phone")
    date_hierarchy = "period"
    autocomplete_fields = ("enrollment",)
    inlines = [PaymentInline]

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("enrollment__student", "enrollment__group")
            .annotate(paid=Coalesce(Sum("payments__amount"), Value(0), output_field=MONEY))
            .annotate(debt=F("amount") - F("discount") - F("paid"))
        )

    @admin.display(description="Student", ordering="enrollment__student__first_name")
    def student(self, obj):
        return obj.enrollment.student.get_full_name()

    @admin.display(description="Group", ordering="enrollment__group__name")
    def group(self, obj):
        return obj.enrollment.group.name

    @admin.display(description="Paid", ordering="paid")
    def paid_total(self, obj):
        return obj.paid

    @admin.display(description="Debt", ordering="debt")
    def debt_total(self, obj):
        return obj.debt


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("paid_at", "invoice", "amount", "method", "received_by", "receipt_no")
    list_filter = ("method", "paid_at")
    search_fields = ("receipt_no",
                     "invoice__enrollment__student__first_name",
                     "invoice__enrollment__student__phone")
    date_hierarchy = "paid_at"
    autocomplete_fields = ("invoice",)
    readonly_fields = ("received_by",)

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if not change:
            obj.received_by = request.user
        super().save_model(request, obj, form, change)
