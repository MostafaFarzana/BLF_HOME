"""Views for Authentication, Profile, UserSettings, Notifications, and Admin Console."""
from datetime import timedelta

from django.db import connection
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import DEFAULT_DASHBOARD_PREFERENCES, Notification, User, UserSettings
from .permissions import IsAdminRole
from .serializers import (
    AdminUserListSerializer,
    AdminUserUpdateSerializer,
    ChangePasswordSerializer,
    ForgotPasswordSerializer,
    LoginSerializer,
    LogoutSerializer,
    NotificationSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    UserSettingsSerializer,
    UserSummarySerializer,
)


def _log_auth_event(user, action: str, status_val: str = "SUCCESS", detail: str = ""):
    """Safely record authentication/admin audit event in history.DeviceLog."""
    try:
        from history.models import DeviceLog

        DeviceLog.objects.create(
            owner=user,
            device=None,
            device_name_snapshot="Account",
            room_name_snapshot="System",
            actor=user,
            source=DeviceLog.Source.AUTH,
            action=action,
            status=status_val,
            error_detail=detail,
        )
    except Exception:
        pass


class RegisterView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=RegisterSerializer, responses={201: UserSummarySerializer}, tags=["Authentication"])
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        _log_auth_event(user, "USER_REGISTERED")
        return Response(
            {
                "message": "Account created successfully.",
                "user": UserSummarySerializer(user).data,
                "access": str(refresh.access_token),
                "refresh": str(refresh),
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=LoginSerializer, tags=["Authentication"])
    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        if not serializer.is_valid():
            errors = serializer.errors
            non_field = errors.get("non_field_errors", [])
            msg = str(non_field[0]) if non_field else "Invalid credentials."
            raise AuthenticationFailed(detail=msg)
        data = serializer.validated_data
        user = User.objects.get(pk=data["user"]["id"])
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        _log_auth_event(user, "USER_LOGIN")
        return Response(data, status=status.HTTP_200_OK)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=LogoutSerializer, tags=["Authentication"])
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            token.blacklist()
        except TokenError:
            return Response(
                {"detail": "Invalid or already blacklisted refresh token."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        _log_auth_event(request.user, "USER_LOGOUT")
        return Response({"message": "Logged out successfully."}, status=status.HTTP_200_OK)


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: UserSummarySerializer}, tags=["Authentication"])
    def get(self, request):
        return Response(UserSummarySerializer(request.user).data, status=status.HTTP_200_OK)

    @extend_schema(request=ProfileUpdateSerializer, responses={200: UserSummarySerializer}, tags=["Authentication"])
    def put(self, request):
        return self._update(request, partial=False)

    @extend_schema(request=ProfileUpdateSerializer, responses={200: UserSummarySerializer}, tags=["Authentication"])
    def patch(self, request):
        return self._update(request, partial=True)

    def _update(self, request, partial: bool):
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        _log_auth_event(user, "PROFILE_UPDATED")
        return Response(UserSummarySerializer(user).data, status=status.HTTP_200_OK)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=ChangePasswordSerializer, tags=["Authentication"])
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password", "updated_at"])
        Notification.objects.create(
            user=user,
            title="Password Changed",
            message="Your account password was updated successfully.",
            level=Notification.Level.INFO,
            category=Notification.Category.SECURITY,
        )
        _log_auth_event(user, "PASSWORD_CHANGED")
        return Response({"message": "Password changed successfully."}, status=status.HTTP_200_OK)


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=ForgotPasswordSerializer, tags=["Authentication"])
    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # Simulated password reset response (never reveals whether email exists)
        return Response(
            {
                "message": (
                    "If an account with that email exists, a simulated password reset link "
                    "has been queued. For local demo access, use the seeded demo credentials or contact an administrator."
                ),
                "simulated": True,
            },
            status=status.HTTP_200_OK,
        )


class UserSettingsView(APIView):
    permission_classes = [IsAuthenticated]

    def _get_settings(self, user):
        settings_obj, _ = UserSettings.objects.get_or_create(
            user=user,
            defaults={"dashboard_preferences": DEFAULT_DASHBOARD_PREFERENCES.copy()},
        )
        return settings_obj

    @extend_schema(responses={200: UserSettingsSerializer}, tags=["Settings"])
    def get(self, request):
        settings_obj = self._get_settings(request.user)
        return Response(UserSettingsSerializer(settings_obj).data, status=status.HTTP_200_OK)

    @extend_schema(request=UserSettingsSerializer, responses={200: UserSettingsSerializer}, tags=["Settings"])
    def patch(self, request):
        settings_obj = self._get_settings(request.user)
        serializer = UserSettingsSerializer(settings_obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(request=UserSettingsSerializer, responses={200: UserSettingsSerializer}, tags=["Settings"])
    def put(self, request):
        settings_obj = self._get_settings(request.user)
        serializer = UserSettingsSerializer(settings_obj, data=request.data, partial=False)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)


class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Notification.objects.filter(user=self.request.user)
        is_read = self.request.query_params.get("is_read")
        if is_read is not None:
            if is_read.lower() in {"true", "1"}:
                qs = qs.filter(is_read=True)
            elif is_read.lower() in {"false", "0"}:
                qs = qs.filter(is_read=False)
        return qs

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
        response.data["unread_count"] = unread_count
        return response


class NotificationMarkReadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Notifications"])
    def post(self, request, pk: int):
        notif = generics.get_object_or_404(Notification, pk=pk, user=request.user)
        notif.is_read = True
        notif.save(update_fields=["is_read"])
        return Response(NotificationSerializer(notif).data, status=status.HTTP_200_OK)


class NotificationMarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Notifications"])
    def post(self, request):
        updated = Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return Response({"marked_read": updated}, status=status.HTTP_200_OK)


# ============================================================
# Administration APIs (Strictly IsAdminRole)
# ============================================================

class AdminUserListView(generics.ListAPIView):
    serializer_class = AdminUserListSerializer
    permission_classes = [IsAuthenticated, IsAdminRole]
    search_fields = ["username", "email", "first_name", "last_name"]
    filterset_fields = ["role", "is_active"]
    ordering_fields = ["date_joined", "username", "email", "last_login"]

    def get_queryset(self):
        return User.objects.annotate(
            room_count=Count("rooms", distinct=True),
            device_count=Count("rooms__devices", distinct=True),
        ).order_by("-date_joined")


class AdminUserDetailView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    @extend_schema(request=AdminUserUpdateSerializer, responses={200: AdminUserListSerializer}, tags=["Administration"])
    def patch(self, request, pk: int):
        target_user = generics.get_object_or_404(User, pk=pk)
        prev_state = {"role": target_user.role, "is_active": target_user.is_active}
        serializer = AdminUserUpdateSerializer(
            target_user, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        updated_user = serializer.save()

        new_state = {"role": updated_user.role, "is_active": updated_user.is_active}
        try:
            from history.models import DeviceLog

            DeviceLog.objects.create(
                owner=updated_user,
                device=None,
                device_name_snapshot=f"User: {updated_user.username}",
                room_name_snapshot="Admin Console",
                actor=request.user,
                source=DeviceLog.Source.ADMIN,
                action="ADMIN_UPDATE_USER",
                previous_state=prev_state,
                new_state=new_state,
                status=DeviceLog.Status.SUCCESS,
            )
        except Exception:
            pass

        if prev_state["is_active"] != new_state["is_active"]:
            Notification.objects.create(
                user=updated_user,
                title="Account Status Changed",
                message=f"Your account has been {'activated' if new_state['is_active'] else 'deactivated'} by an administrator.",
                level=Notification.Level.WARNING if not new_state["is_active"] else Notification.Level.SUCCESS,
                category=Notification.Category.SECURITY,
            )

        annotated = User.objects.annotate(
            room_count=Count("rooms", distinct=True),
            device_count=Count("rooms__devices", distinct=True),
        ).get(pk=updated_user.pk)
        return Response(AdminUserListSerializer(annotated).data, status=status.HTTP_200_OK)


class AdminStatisticsView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    @extend_schema(tags=["Administration"])
    def get(self, request):
        from devices.models import Device, DeviceCategory, Room
        from history.models import DeviceLog
        from schedules.models import Schedule, ScheduleExecution

        total_users = User.objects.count()
        active_users = User.objects.filter(is_active=True).count()
        admin_users = User.objects.filter(role=User.Role.ADMIN).count()
        total_rooms = Room.objects.count()
        total_devices = Device.objects.count()
        active_devices = Device.objects.filter(is_on=True).count()
        online_devices = Device.objects.filter(connection_status="ONLINE").count()
        offline_devices = Device.objects.filter(connection_status="OFFLINE").count()
        total_categories = DeviceCategory.objects.count()
        total_schedules = Schedule.objects.count()
        enabled_schedules = Schedule.objects.filter(is_enabled=True).count()

        exec_counts = ScheduleExecution.objects.aggregate(
            total=Count("id"),
            success=Count("id", filter=Q(status="SUCCESS")),
            failed=Count("id", filter=Q(status="FAILED")),
            skipped=Count("id", filter=Q(status="SKIPPED")),
        )
        total_exec = exec_counts["total"] or 0
        success_rate = round((exec_counts["success"] / total_exec) * 100, 1) if total_exec > 0 else 100.0

        # 7-day platform activity trend
        start_date = timezone.now() - timedelta(days=6)
        trend_qs = (
            DeviceLog.objects.filter(created_at__gte=start_date)
            .annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(
                total=Count("id"),
                success=Count("id", filter=Q(status="SUCCESS")),
                failed=Count("id", filter=Q(status="FAILED")),
            )
            .order_by("day")
        )
        activity_trend = [
            {
                "date": str(item["day"]),
                "total": item["total"],
                "success": item["success"],
                "failed": item["failed"],
            }
            for item in trend_qs
        ]

        # Database health probe
        db_ok = True
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception:
            db_ok = False

        return Response(
            {
                "users": {
                    "total": total_users,
                    "active": active_users,
                    "inactive": total_users - active_users,
                    "admins": admin_users,
                },
                "rooms": {"total": total_rooms},
                "devices": {
                    "total": total_devices,
                    "active": active_devices,
                    "standby": total_devices - active_devices,
                    "online": online_devices,
                    "offline": offline_devices,
                    "offline_rate_percent": round((offline_devices / total_devices) * 100, 1) if total_devices else 0.0,
                },
                "categories": {"total": total_categories},
                "schedules": {
                    "total": total_schedules,
                    "enabled": enabled_schedules,
                    "executions_total": total_exec,
                    "executions_success": exec_counts["success"],
                    "executions_failed": exec_counts["failed"],
                    "executions_skipped": exec_counts["skipped"],
                    "success_rate_percent": success_rate,
                },
                "activity_trend": activity_trend,
                "system_health": {
                    "status": "HEALTHY" if db_ok else "DEGRADED",
                    "database_connected": db_ok,
                    "simulation_mode": True,
                    "api_version": "1.0.0",
                    "checked_at": timezone.now().isoformat(),
                },
            },
            status=status.HTTP_200_OK,
        )


class AdminActivityListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsAdminRole]
    search_fields = ["action", "device_name_snapshot", "room_name_snapshot", "error_detail", "owner__username"]
    filterset_fields = ["source", "status", "owner"]

    def get_serializer_class(self):
        from history.serializers import DeviceLogSerializer

        return DeviceLogSerializer

    def get_queryset(self):
        from history.models import DeviceLog

        return DeviceLog.objects.select_related("owner", "actor", "device").order_by("-created_at")
