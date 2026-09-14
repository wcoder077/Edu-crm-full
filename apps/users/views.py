from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import serializers as drf_serializers
from rest_framework import status
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.common.permissions import IsAdmin

from .models import User
from .serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    UserSerializer,
    UserWriteSerializer,
)


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    # Caps password guessing at 10 tries a minute per client.
    throttle_scope = "login"


class RefreshView(TokenRefreshView):
    throttle_scope = "login"


class LogoutRequestSerializer(drf_serializers.Serializer):
    refresh = drf_serializers.CharField()


@extend_schema(
    request=LogoutRequestSerializer,
    responses={204: OpenApiResponse(description="Refresh token blacklisted.")},
)
class LogoutView(APIView):
    """Blacklists the refresh token so it cannot be exchanged again.

    The access token stays valid until it expires (15 minutes) — that is the
    trade-off of stateless JWT, and the reason the lifetime is short.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh = request.data.get("refresh")
        if not refresh:
            return Response(
                {"refresh": ["This field is required."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            RefreshToken(refresh).blacklist()
        except TokenError:
            return Response(
                {"refresh": ["Token is invalid or already blacklisted."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(RetrieveUpdateAPIView):
    """GET and PATCH the signed-in user's own profile.

    There is no `pk` in the URL by design: the object is always
    request.user, so no id can be tampered with to read someone else.
    """

    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


@extend_schema(
    request=ChangePasswordSerializer,
    responses={204: OpenApiResponse(description="Password changed.")},
)
class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(
    request=PasswordResetRequestSerializer,
    responses={202: OpenApiResponse(
        description="Always 202, whether or not the number is registered."
    )},
)
class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        # Always 202, always the same body — see the serializer for why.
        return Response(
            {"detail": "If that number is registered, a code has been sent."},
            status=status.HTTP_202_ACCEPTED,
        )


@extend_schema(
    request=PasswordResetConfirmSerializer,
    responses={204: OpenApiResponse(description="Password replaced, old sessions ended.")},
)
class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserViewSet(ModelViewSet):
    """Admin-only directory of students, teachers and administrators."""

    permission_classes = [IsAdmin]
    queryset = User.objects.all()

    filterset_fields = ["role", "is_active"]
    search_fields = ["first_name", "last_name", "phone", "email"]
    ordering_fields = ["first_name", "last_name", "date_joined"]
    ordering = ["first_name", "last_name"]

    # No destroy: users are deactivated, not deleted. Half the tables in this
    # project point at User with on_delete=PROTECT, so a real delete would
    # either fail or take history with it.
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return UserWriteSerializer
        return UserSerializer
