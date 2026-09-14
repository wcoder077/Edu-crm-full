from django.contrib import admin

from .models import Enrollment, GroupSchedule, StudyGroup


class GroupScheduleInline(admin.TabularInline):
    model = GroupSchedule
    extra = 1


class EnrollmentInline(admin.TabularInline):
    model = Enrollment
    extra = 0
    # The frozen price must never be edited casually from inside the group
    # screen — changing it silently rewrites what the student owes.
    readonly_fields = ("monthly_fee",)
    autocomplete_fields = ("student",)


@admin.register(StudyGroup)
class StudyGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "course", "teacher", "status", "monthly_fee",
                    "student_count", "start_date")
    list_filter = ("status", "course", "teacher")
    search_fields = ("name", "room")
    autocomplete_fields = ("teacher",)
    date_hierarchy = "start_date"
    inlines = [GroupScheduleInline, EnrollmentInline]

    def get_queryset(self, request):
        # Without select_related the changelist fires a query per row for
        # course and teacher.
        return super().get_queryset(request).select_related("course", "teacher")

    @admin.display(description="Students")
    def student_count(self, obj):
        return obj.enrollments.filter(status=Enrollment.Status.ACTIVE).count()


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "group", "monthly_fee", "status", "joined_on", "left_on")
    list_filter = ("status", "group")
    search_fields = ("student__first_name", "student__last_name", "student__phone")
    autocomplete_fields = ("student", "group")
    readonly_fields = ("monthly_fee",)
