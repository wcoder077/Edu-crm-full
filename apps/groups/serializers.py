from django.db import transaction
from rest_framework import serializers

from apps.users.models import User

from .models import Enrollment, GroupSchedule, StudyGroup


class GroupScheduleSerializer(serializers.ModelSerializer):
    weekday_display = serializers.CharField(source="get_weekday_display", read_only=True)

    class Meta:
        model = GroupSchedule
        fields = ["id", "weekday", "weekday_display", "start_time", "end_time"]

    def validate(self, attrs):
        start, end = attrs.get("start_time"), attrs.get("end_time")
        if start and end and end <= start:
            raise serializers.ValidationError(
                {"end_time": "End time must be after start time."}
            )
        return attrs


class StudyGroupListSerializer(serializers.ModelSerializer):
    """Compact shape for the groups grid — no nested objects, no extra queries."""

    course_name = serializers.CharField(source="course.name", read_only=True)
    teacher_name = serializers.CharField(source="teacher.get_full_name", read_only=True)
    schedule = GroupScheduleSerializer(many=True, read_only=True)
    students_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = StudyGroup
        fields = [
            "id", "name", "course", "course_name", "teacher", "teacher_name",
            "monthly_fee", "room", "capacity", "students_count",
            "start_date", "end_date", "status", "schedule",
        ]


class StudyGroupWriteSerializer(serializers.ModelSerializer):
    schedule = GroupScheduleSerializer(many=True, required=False)
    # Declared explicitly against ALL users. DRF would otherwise build this
    # field from the model's limit_choices_to and answer a student id with
    # "object does not exist" — technically safe, but a useless message and a
    # rule that lives in the wrong layer. The check belongs in
    # validate_teacher() below, where it can say what is actually wrong.
    teacher = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())

    class Meta:
        model = StudyGroup
        fields = [
            "id", "name", "course", "teacher", "monthly_fee", "room",
            "capacity", "start_date", "end_date", "status", "schedule",
        ]
        # monthly_fee may be omitted — it is then copied from the course.
        extra_kwargs = {"monthly_fee": {"required": False}}

    def validate_teacher(self, user):
        if user.role != User.Role.TEACHER:
            raise serializers.ValidationError("Selected user is not a teacher.")
        if not user.is_active:
            raise serializers.ValidationError("Selected teacher is not active.")
        return user

    def validate(self, attrs):
        # Freeze the price at creation time. After this the group keeps its
        # own fee and a change to Course.default_monthly_fee never reaches it.
        if not self.instance and "monthly_fee" not in attrs:
            course = attrs.get("course")
            if course is not None:
                attrs["monthly_fee"] = course.default_monthly_fee
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        schedule = validated_data.pop("schedule", [])
        group = StudyGroup.objects.create(**validated_data)
        GroupSchedule.objects.bulk_create(
            [GroupSchedule(group=group, **slot) for slot in schedule]
        )
        return group

    @transaction.atomic
    def update(self, instance, validated_data):
        schedule = validated_data.pop("schedule", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if schedule is not None:
            # Replace the whole weekly plan — partial slot edits are their own
            # endpoint, not a side effect of updating the group.
            instance.schedule.all().delete()
            GroupSchedule.objects.bulk_create(
                [GroupSchedule(group=instance, **slot) for slot in schedule]
            )
        return instance

    def to_representation(self, instance):
        return StudyGroupListSerializer(instance, context=self.context).data


class EnrollmentSerializer(serializers.ModelSerializer):
    student = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    student_name = serializers.CharField(source="student.get_full_name", read_only=True)
    student_phone = serializers.CharField(source="student.phone", read_only=True)
    group_name = serializers.CharField(source="group.name", read_only=True)

    class Meta:
        model = Enrollment
        fields = [
            "id", "student", "student_name", "student_phone",
            "group", "group_name", "monthly_fee",
            "joined_on", "left_on", "status",
        ]
        # The fee is NEVER accepted from the client: it is copied from the
        # group. A client-supplied price is a discount nobody approved.
        read_only_fields = ["monthly_fee"]

    def validate_student(self, user):
        if user.role != User.Role.STUDENT:
            raise serializers.ValidationError("Selected user is not a student.")
        if not user.is_active:
            raise serializers.ValidationError("Selected student is not active.")
        return user

    def validate(self, attrs):
        group = attrs.get("group") or getattr(self.instance, "group", None)
        student = attrs.get("student") or getattr(self.instance, "student", None)

        if group is not None and student is not None and self.instance is None:
            if Enrollment.objects.filter(
                student=student, group=group, status=Enrollment.Status.ACTIVE
            ).exists():
                raise serializers.ValidationError(
                    {"student": "This student is already active in this group."}
                )
            active = Enrollment.objects.filter(
                group=group, status=Enrollment.Status.ACTIVE
            ).count()
            if active >= group.capacity:
                raise serializers.ValidationError(
                    {"group": f"Group is full ({group.capacity} students)."}
                )
        return attrs

    def create(self, validated_data):
        validated_data["monthly_fee"] = validated_data["group"].monthly_fee
        return super().create(validated_data)
