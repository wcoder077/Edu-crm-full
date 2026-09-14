from django.apps import AppConfig


class AttendanceConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    # Full python path, because the app lives inside the `apps/` package.
    name = "apps.attendance"
    # Short label keeps table names and migrations as `attendance_*` instead of
    # `apps_attendance_*`, and keeps `attendance.ModelName` references readable.
    label = "attendance"
    verbose_name = "Attendance"
