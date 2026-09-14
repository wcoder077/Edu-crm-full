from django.apps import AppConfig


class CoursesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    # Full python path, because the app lives inside the `apps/` package.
    name = "apps.courses"
    # Short label keeps table names and migrations as `courses_*` instead of
    # `apps_courses_*`, and keeps `courses.ModelName` references readable.
    label = "courses"
    verbose_name = "Courses"
