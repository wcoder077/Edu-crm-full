from django.apps import AppConfig


class PaymentsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    # Full python path, because the app lives inside the `apps/` package.
    name = "apps.payments"
    # Short label keeps table names and migrations as `payments_*` instead of
    # `apps_payments_*`, and keeps `payments.ModelName` references readable.
    label = "payments"
    verbose_name = "Payments"
