from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("auth/", include("apps.users.urls")),
    path("users/", include("apps.users.user_urls")),
    path("courses/", include("apps.courses.urls")),
    path("", include("apps.groups.urls")),        # /groups/, /enrollments/
    path("", include("apps.attendance.urls")),    # /lessons/, /attendance/
    path("", include("apps.payments.urls")),      # /invoices/, /payments/
    path("applications/", include("apps.applications.urls")),
    path("", include("apps.common.urls")),        # /dashboard/, /health/
    # Machine-readable contract for the React client.
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]
