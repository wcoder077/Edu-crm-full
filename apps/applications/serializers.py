from rest_framework import serializers

from apps.courses.models import Course

from .models import Application


class ApplicationCreateSerializer(serializers.ModelSerializer):
    """Public endpoint. Every field is write-only, so the response carries
    nothing but the new id.

    SECURITY: if this serializer echoed the saved object back, the form would
    double as a read endpoint — and `status`, `assigned_to` and internal
    comments would leak to anyone who can submit it.
    """

    course = serializers.PrimaryKeyRelatedField(
        queryset=Course.objects.filter(is_active=True),
        required=False,
        allow_null=True,
        write_only=True,
    )

    class Meta:
        model = Application
        fields = ["id", "full_name", "phone", "course", "source", "comment"]
        extra_kwargs = {
            "full_name": {"write_only": True},
            "phone": {"write_only": True},
            "source": {"write_only": True},
            "comment": {"write_only": True},
        }


class ApplicationSerializer(serializers.ModelSerializer):
    course_name = serializers.CharField(source="course.name", read_only=True)
    assigned_to_name = serializers.CharField(
        source="assigned_to.get_full_name", read_only=True
    )

    class Meta:
        model = Application
        fields = [
            "id", "full_name", "phone", "course", "course_name", "source",
            "comment", "status", "assigned_to", "assigned_to_name",
            "converted_student", "created_at", "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]
