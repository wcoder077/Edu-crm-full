from django.apps import AppConfig


class UsersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    # Full python path, because the app lives inside the `apps/` package.
    name = "apps.users"
    # Short label keeps table names and migrations as `users_*` instead of
    # `apps_users_*`, and keeps `users.ModelName` references readable.
    label = "users"
    verbose_name = "Users"
