from rest_framework.routers import DefaultRouter

from .views import EnrollmentViewSet, StudyGroupViewSet

router = DefaultRouter()
router.register("groups", StudyGroupViewSet, basename="group")
router.register("enrollments", EnrollmentViewSet, basename="enrollment")

urlpatterns = router.urls
