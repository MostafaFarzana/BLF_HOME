"""Serializers for authentication, profile, settings, notifications, and admin user management."""
from zoneinfo import available_timezones

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.db.models import Q
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from .models import DEFAULT_DASHBOARD_PREFERENCES, Notification, User, UserSettings


class UserSummarySerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "phone_number",
            "is_active",
            "is_staff",
            "date_joined",
            "last_login",
            "updated_at",
        ]
        read_only_fields = ["id", "role", "is_active", "is_staff", "date_joined", "last_login", "updated_at"]

    def get_full_name(self, obj) -> str:
        name = f"{obj.first_name} {obj.last_name}".strip()
        return name or obj.username


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})
    password_confirm = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ["username", "email", "first_name", "last_name", "phone_number", "password", "password_confirm"]

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("An account with this email address already exists.")
        return normalized

    def validate_username(self, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 3:
            raise serializers.ValidationError("Username must be at least 3 characters long.")
        if User.objects.filter(username__iexact=normalized).exists():
            raise serializers.ValidationError("This username is already taken.")
        return normalized

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        validate_password(attrs["password"])
        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        password = validated_data.pop("password")
        user = User.objects.create_user(
            password=password,
            role=User.Role.USER,
            **validated_data,
        )
        UserSettings.objects.get_or_create(
            user=user,
            defaults={"dashboard_preferences": DEFAULT_DASHBOARD_PREFERENCES.copy()},
        )
        Notification.objects.create(
            user=user,
            title="Welcome to SmartHome",
            message="Your account is ready. Add a room and connect simulated devices to start automating.",
            level=Notification.Level.SUCCESS,
            category=Notification.Category.SYSTEM,
        )
        return user


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(required=True, help_text="Username or email address")
    password = serializers.CharField(required=True, write_only=True, style={"input_type": "password"})

    def validate(self, attrs):
        identifier = attrs["username"].strip()
        password = attrs["password"]

        # Look up user by username or email (case-insensitive)
        matched_user = User.objects.filter(
            Q(username__iexact=identifier) | Q(email__iexact=identifier)
        ).first()

        if matched_user is None:
            raise serializers.ValidationError("Invalid credentials. Please check your username/email and password.")

        if not matched_user.is_active:
            raise serializers.ValidationError("This account has been deactivated. Contact an administrator.")

        user = authenticate(
            request=self.context.get("request"),
            username=matched_user.username,
            password=password,
        )
        if user is None:
            raise serializers.ValidationError("Invalid credentials. Please check your username/email and password.")

        refresh = RefreshToken.for_user(user)
        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": UserSummarySerializer(user).data,
        }


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(required=True)


class ProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "phone_number"]

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        user = self.instance
        if User.objects.filter(email__iexact=normalized).exclude(pk=user.pk).exists():
            raise serializers.ValidationError("An account with this email address already exists.")
        return normalized


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(required=True, write_only=True, min_length=8)
    new_password_confirm = serializers.CharField(required=True, write_only=True, min_length=8)

    def validate_current_password(self, value: str) -> str:
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": "New passwords do not match."})
        validate_password(attrs["new_password"], user=self.context["request"].user)
        return attrs


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)


class UserSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserSettings
        fields = [
            "id",
            "theme",
            "timezone",
            "temperature_unit",
            "currency_symbol",
            "electricity_tariff_per_kwh",
            "notify_schedule_runs",
            "notify_offline_alerts",
            "notify_security_events",
            "dashboard_preferences",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_at"]

    def validate_timezone(self, value: str) -> str:
        if value not in available_timezones() and value != "UTC":
            raise serializers.ValidationError(f"Unsupported timezone: '{value}'. Use a valid IANA timezone.")
        return value

    def validate_dashboard_preferences(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("dashboard_preferences must be a JSON object.")
        if "widgets" in value:
            widgets = value["widgets"]
            if not isinstance(widgets, list):
                raise serializers.ValidationError("widgets must be a list.")
            for w in widgets:
                if not isinstance(w, dict) or "id" not in w or "visible" not in w:
                    raise serializers.ValidationError("Each widget entry must contain 'id' and 'visible'.")
        return value


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "title", "message", "level", "category", "is_read", "created_at"]
        read_only_fields = ["id", "title", "message", "level", "category", "created_at"]


class AdminUserListSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    room_count = serializers.IntegerField(read_only=True, default=0)
    device_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "phone_number",
            "is_active",
            "is_staff",
            "room_count",
            "device_count",
            "date_joined",
            "last_login",
            "updated_at",
        ]

    def get_full_name(self, obj) -> str:
        name = f"{obj.first_name} {obj.last_name}".strip()
        return name or obj.username


class AdminUserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["role", "is_active", "first_name", "last_name", "phone_number"]

    def validate(self, attrs):
        request_user = self.context["request"].user
        target_user = self.instance
        if target_user.id == request_user.id:
            if attrs.get("is_active") is False:
                raise serializers.ValidationError({"is_active": "Administrators cannot deactivate their own account."})
            if "role" in attrs and attrs["role"] != User.Role.ADMIN:
                raise serializers.ValidationError({"role": "Administrators cannot remove their own ADMIN role."})
        return attrs
