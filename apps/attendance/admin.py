from django.contrib import admin

from .models import Attendance, Lesson


class AttendanceInline(admin.TabularInline):
    model = Attendance
    extra = 0
    autocomplete_fields = ("student",)
    readonly_fields = ("marked_by",)


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("date", "start_time", "group", "topic", "taught_by", "status")
    list_filter = ("status", "group", "date")
    search_fields = ("topic", "group__name")
    date_hierarchy = "date"
    autocomplete_fields = ("group", "taught_by")
    inlines = [AttendanceInline]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("group", "taught_by")


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("lesson", "student", "status", "marked_by", "created_at")
    list_filter = ("status", "lesson__group")
    search_fields = ("student__first_name", "student__last_name", "student__phone")
    autocomplete_fields = ("lesson", "student")
    readonly_fields = ("marked_by",)
