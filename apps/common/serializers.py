from rest_framework import serializers


class AdminDashboardSerializer(serializers.Serializer):
    active_students = serializers.IntegerField()
    active_groups = serializers.IntegerField()
    active_teachers = serializers.IntegerField()
    period = serializers.DateField()
    billed = serializers.DecimalField(max_digits=14, decimal_places=2)
    collected = serializers.DecimalField(max_digits=14, decimal_places=2)
    debtors_count = serializers.IntegerField()
    debtors_total = serializers.DecimalField(max_digits=14, decimal_places=2)
    new_applications = serializers.IntegerField()
    lessons_today = serializers.IntegerField()
    lessons_unmarked_today = serializers.IntegerField()


class TeacherDashboardSerializer(serializers.Serializer):
    my_groups = serializers.IntegerField()
    my_students = serializers.IntegerField()
    lessons_today = serializers.IntegerField()
    lessons_unmarked_today = serializers.IntegerField()
    average_attendance = serializers.FloatField()


class StudentDashboardSerializer(serializers.Serializer):
    my_groups = serializers.IntegerField()
    attendance_rate = serializers.FloatField()
    lessons_attended = serializers.IntegerField()
    lessons_total = serializers.IntegerField()
    debt = serializers.DecimalField(max_digits=14, decimal_places=2)
