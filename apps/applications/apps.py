from django.apps import AppConfig


class ApplicationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    # Full python path, because the app lives inside the `apps/` package.
    name = "apps.applications"
    # Short label keeps table names and migrations as `applications_*` instead of
    # `apps_applications_*`, and keeps `applications.ModelName` references readable.
    label = "applications"
    verbose_name = "Applications"
