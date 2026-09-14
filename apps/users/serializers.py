from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.contrib.auth.password_validation import validate_password
from django.db.models import F
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from .models import PasswordResetCode, User
from .notifications import send_message
from .services import issue_reset_code


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="get_full_name", read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "phone", "first_name", "last_name", "full_name", "email",
            "role", "birth_date", "parent_phone", "is_active", "date_joined",
        ]
        # `role` and `is_active` are read-only HERE on purpose: this
        # serializer also backs PATCH /auth/me/, and a user editing their own
        # profile must never be able to promote themselves to admin.
        read_only_fields = ["id", "role", "is_active", "date_joined"]


class LoginSerializer(TokenObtainPairSerializer):
    """Adds a couple of display claims and returns the user with the tokens."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        # SECURITY: a JWT payload is base64, NOT encrypted — anyone holding
        # the token can read these claims. They exist so the React app can
        # pick a layout without an extra request. The backend NEVER authorizes
        # on them: simplejwt reloads the user from the database on every
        # request, so request.user.role is always the current value.
        token["role"] = user.role
        token["full_name"] = user.get_full_name()
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate_old_password(self, value):
        # Requiring the current password stops an attacker with a stolen
        # access token from locking the real owner out.
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate_new_password(self, value):
        validate_password(value, self.context["request"].user)
        return value

    def save(self, **kwargs):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.save(update_fields=["password"])
        return user


class PasswordResetRequestSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=13)

    def save(self, **kwargs):
        phone = self.validated_data["phone"]
        user = User.objects.filter(phone=phone, is_active=True).first()

        # SECURITY: an unknown number produces exactly the same response as a
        # known one. Anything else turns this endpoint into a way to test
        # which phone numbers have accounts in the system.
        if user is None:
            return

        code = issue_reset_code(user)
        minutes = int(settings.PASSWORD_RESET_CODE_TTL.total_seconds() // 60)
        send_message(
            phone,
            f"Edu CRM tasdiqlash kodi: {code}\n"
            f"Kod {minutes} daqiqa amal qiladi. Hech kimga bermang.",
        )


class PasswordResetConfirmSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=13)
    code = serializers.CharField(max_length=12)
    new_password = serializers.CharField(write_only=True)

    # One message for every failure mode, so the response never reveals
    # whether the phone exists, the code expired, or the code was wrong.
    INVALID = "Code is invalid or expired."

    def validate(self, attrs):
        user = User.objects.filter(phone=attrs["phone"], is_active=True).first()

        reset = None
        if user is not None:
            reset = (
                PasswordResetCode.objects.filter(
                    user=user,
                    used_at__isnull=True,
                    expires_at__gt=timezone.now(),
                    attempts__lt=settings.PASSWORD_RESET_MAX_ATTEMPTS,
                )
                .order_by("-created_at")
                .first()
            )

        if reset is None or not check_password(attrs["code"], reset.code_hash):
            if reset is not None:
                # Count the miss, so brute-forcing a 6-digit code runs out of
                # tries long before it runs out of combinations.
                PasswordResetCode.objects.filter(pk=reset.pk).update(
                    attempts=F("attempts") + 1
                )
            raise serializers.ValidationError({"code": self.INVALID})

        validate_password(attrs["new_password"], user)
        attrs["user"] = user
        attrs["reset"] = reset
        return attrs

    def save(self, **kwargs):
        user = self.validated_data["user"]
        reset = self.validated_data["reset"]

        user.set_password(self.validated_data["new_password"])
        user.save(update_fields=["password"])

        reset.used_at = timezone.now()
        reset.save(update_fields=["used_at"])

        # A password reset must end every session opened with the old
        # password — otherwise whoever stole the account keeps their token.
        for token in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=token)

        return user


class UserWriteSerializer(serializers.ModelSerializer):
    """Admin-only creation and editing of staff and students.

    There is no public registration endpoint in this system on purpose: the
    only way in from outside is an Application, which an admin then converts.
    """

    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = [
            "id", "phone", "first_name", "last_name", "email", "role",
            "birth_date", "parent_phone", "is_active", "password",
        ]

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        if not password:
            raise serializers.ValidationError(
                {"password": "This field is required when creating a user."}
            )
        # create_user hashes the password and runs the phone validator.
        return User.objects.create_user(password=password, **validated_data)

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        user = super().update(instance, validated_data)
        if password:
            user.set_password(password)
            user.save(update_fields=["password"])
        return user

    def to_representation(self, instance):
        return UserSerializer(instance, context=self.context).data
