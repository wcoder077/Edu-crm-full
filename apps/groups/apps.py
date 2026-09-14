from django.apps import AppConfig


class GroupsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    # Full python path, because the app lives inside the `apps/` package.
    name = "apps.groups"
    # Short label keeps table names and migrations as `groups_*` instead of
    # `apps_groups_*`, and keeps `groups.ModelName` references readable.
    label = "groups"
    verbose_name = "Study groups"
