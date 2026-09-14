from django.apps import AppConfig


class CommonConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    # Full python path, because the app lives inside the `apps/` package.
    name = "apps.common"
    # Short label keeps table names and migrations as `common_*` instead of
    # `apps_common_*`, and keeps `common.ModelName` references readable.
    label = "common"
    verbose_name = "Common"
