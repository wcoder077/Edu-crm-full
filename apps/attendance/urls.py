from rest_framework.routers import DefaultRouter

from .views import AttendanceViewSet, LessonViewSet

router = DefaultRouter()
router.register("lessons", LessonViewSet, basename="lesson")
router.register("attendance", AttendanceViewSet, basename="attendance")

urlpatterns = router.urls
