from django.db import transaction
from rest_framework import serializers

from apps.groups.models import Enrollment

from .models import Attendance, Lesson


class AttendanceSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.get_full_name", read_only=True)

    class Meta:
        model = Attendance
        fields = [
            "id", "lesson", "student", "student_name", "status", "note",
            "marked_by", "created_at",
        ]
        # Set from request.user, never from the payload — otherwise a teacher
        # could sign someone else's name to their entry.
        read_only_fields = ["marked_by", "created_at"]


class LessonSerializer(serializers.ModelSerializer):
    group_name = serializers.CharField(source="group.name", read_only=True)
    taught_by_name = serializers.CharField(source="taught_by.get_full_name", read_only=True)
    present_count = serializers.IntegerField(read_only=True)
    marked_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Lesson
        fields = [
            "id", "group", "group_name", "date", "start_time", "topic",
            "taught_by", "taught_by_name", "status", "cancel_reason",
            "present_count", "marked_count",
        ]


class AttendanceEntrySerializer(serializers.Serializer):
    student = serializers.IntegerField()
    status = serializers.ChoiceField(choices=Attendance.Status.choices)
    note = serializers.CharField(required=False, allow_blank=True, max_length=200)


class AttendanceBulkSerializer(serializers.Serializer):
    """Marks a whole lesson in one request.

    The UI shows twenty students and one Save button, so the API takes twenty
    rows at once. One request also means one transaction: a half-marked
    register is worse than an unmarked one.
    """

    entries = AttendanceEntrySerializer(many=True, allow_empty=False)

    def validate_entries(self, entries):
        seen = set()
        for entry in entries:
            if entry["student"] in seen:
                raise serializers.ValidationError(
                    f"Student {entry['student']} appears twice."
                )
            seen.add(entry["student"])

        lesson = self.context["lesson"]
        # Only students actually enrolled in THIS group may be marked. Without
        # this check any user id in the payload would get an attendance row.
        allowed = set(
            Enrollment.objects.filter(
                group=lesson.group, status=Enrollment.Status.ACTIVE
            ).values_list("student_id", flat=True)
        )
        unknown = seen - allowed
        if unknown:
            raise serializers.ValidationError(
                f"Not active students of this group: {sorted(unknown)}"
            )
        return entries

    @transaction.atomic
    def save(self, **kwargs):
        lesson = self.context["lesson"]
        marker = self.context["request"].user

        for entry in self.validated_data["entries"]:
            Attendance.objects.update_or_create(
                lesson=lesson,
                student_id=entry["student"],
                defaults={
                    "status": entry["status"],
                    "note": entry.get("note", ""),
                    "marked_by": marker,
                },
            )

        # Marking the register is what turns a scheduled lesson into a held one.
        if lesson.status == Lesson.Status.SCHEDULED:
            lesson.status = Lesson.Status.HELD
            lesson.taught_by = lesson.taught_by or marker
            lesson.save(update_fields=["status", "taught_by", "updated_at"])

        return lesson
