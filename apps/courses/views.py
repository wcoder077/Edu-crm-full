from rest_framework.viewsets import ModelViewSet

from apps.common.permissions import IsAdminOrReadOnly

from .models import Course
from .serializers import CourseSerializer


class CourseViewSet(ModelViewSet):
    """The catalogue. Everyone signed in may read it; only admins may edit.

    Teachers and students need course names all over the UI, so read access
    is open to them — but a teacher must never be able to change a price.
    """

    serializer_class = CourseSerializer
    permission_classes = [IsAdminOrReadOnly]
    queryset = CourseSerializer.annotate(Course.objects.all())

    filterset_fields = ["is_active"]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "default_monthly_fee", "created_at"]
    ordering = ["name"]
