from django.db.models import Count, Q
from rest_framework import serializers

from .models import Course


class CourseSerializer(serializers.ModelSerializer):
    active_groups = serializers.IntegerField(read_only=True)

    class Meta:
        model = Course
        fields = [
            "id", "name", "description", "duration_months", "lessons_per_week",
            "default_monthly_fee", "is_active", "active_groups",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    @staticmethod
    def annotate(queryset):
        return queryset.annotate(
            active_groups=Count("groups", filter=Q(groups__status="active"), distinct=True)
        )
