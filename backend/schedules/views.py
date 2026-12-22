"""Views for Schedules, Execution History, Cron Run-Due Endpoint, and Smart Routines."""
from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from users.permissions import IsOwner

from .models import Schedule, ScheduleExecution, SmartRoutine
from .serializers import ScheduleExecutionSerializer, ScheduleSerializer, SmartRoutineSerializer
from .services import compute_next_execution, execute_routine, execute_schedule, run_due_schedules


class ScheduleViewSet(viewsets.ModelViewSet):
    """User-scoped CRUD, toggle, and immediate test execution for device schedules."""

    serializer_class = ScheduleSerializer
    permission_classes = [IsAuthenticated, IsOwner]
    filterset_fields = ["device", "action", "recurrence_type", "is_enabled"]
    search_fields = ["name", "device__name", "device__room__name"]
    ordering_fields = ["next_execution_at", "scheduled_time", "created_at", "name"]

    def get_queryset(self):
        return (
            Schedule.objects.filter(owner=self.request.user)
            .select_related("owner", "device", "device__room")
            .order_by("next_execution_at", "name")
        )

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @extend_schema(tags=["Schedules"])
    @action(detail=True, methods=["post"], url_path="toggle")
    def toggle(self, request, pk=None):
        schedule = self.get_object()
        if "is_enabled" in request.data:
            schedule.is_enabled = bool(request.data["is_enabled"])
        else:
            schedule.is_enabled = not schedule.is_enabled
        schedule.next_execution_at = compute_next_execution(schedule) if schedule.is_enabled else None
        schedule.save(update_fields=["is_enabled", "next_execution_at", "updated_at"])
        return Response(
            {
                "message": f"Schedule {'enabled' if schedule.is_enabled else 'disabled'}.",
                "schedule": ScheduleSerializer(schedule).data,
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(tags=["Schedules"])
    @action(detail=True, methods=["post"], url_path="execute")
    def execute(self, request, pk=None):
        schedule = self.get_object()
        execution_key = request.data.get("execution_key")
        execution, created = execute_schedule(
            schedule=schedule,
            triggered_by=ScheduleExecution.TriggeredBy.MANUAL,
            actor=request.user,
            execution_key=execution_key,
        )
        return Response(
            {
                "message": (
                    "Schedule executed." if created else "Duplicate execution key ignored (idempotent)."
                ),
                "idempotent_duplicate": not created,
                "execution": ScheduleExecutionSerializer(execution).data,
                "schedule": ScheduleSerializer(schedule).data,
            },
            status=status.HTTP_200_OK,
        )


class ScheduleExecutionListView(generics.ListAPIView):
    serializer_class = ScheduleExecutionSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["schedule", "status", "triggered_by"]
    search_fields = ["schedule__name", "schedule__device__name", "result_details"]

    def get_queryset(self):
        return (
            ScheduleExecution.objects.filter(schedule__owner=self.request.user)
            .select_related("schedule", "schedule__device", "schedule__device__room")
            .order_by("-started_at")
        )


class RunDueSchedulesView(APIView):
    """
    Internal cron-compatible endpoint to trigger due schedules.
    Protected by either an authenticated ADMIN user OR matching CRON_SECRET header
    (`X-Cron-Secret: <secret>` or `Authorization: Bearer <secret>`).
    """

    permission_classes = [AllowAny]

    def _is_authorized(self, request) -> bool:
        user = request.user
        if user and user.is_authenticated and (getattr(user, "role", None) == "ADMIN" or user.is_superuser):
            return True
        configured_secret = getattr(settings, "CRON_SECRET", "")
        if not configured_secret:
            return False
        header_secret = request.headers.get("X-Cron-Secret", "").strip()
        auth_header = request.headers.get("Authorization", "").strip()
        bearer_secret = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else ""
        return header_secret == configured_secret or bearer_secret == configured_secret

    @extend_schema(tags=["Schedules"])
    def post(self, request):
        if not self._is_authorized(request):
            return Response(
                {"error": "forbidden", "detail": "Admin authentication or valid CRON_SECRET is required."},
                status=status.HTTP_403_FORBIDDEN,
            )
        summary = run_due_schedules()
        return Response(summary, status=status.HTTP_200_OK)

    @extend_schema(tags=["Schedules"])
    def get(self, request):
        # Vercel Cron invokes endpoints with HTTP GET
        return self.post(request)


class SmartRoutineViewSet(viewsets.ModelViewSet):
    """User-scoped SmartRoutine CRUD and one-click multi-device execution."""

    serializer_class = SmartRoutineSerializer
    permission_classes = [IsAuthenticated, IsOwner]
    search_fields = ["name", "description"]
    filterset_fields = ["is_active"]

    def get_queryset(self):
        return (
            SmartRoutine.objects.filter(owner=self.request.user)
            .prefetch_related("actions__device__room")
            .order_by("name")
        )

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @extend_schema(tags=["Smart Routines"])
    @action(detail=True, methods=["post"], url_path="execute")
    def execute(self, request, pk=None):
        routine = self.get_object()
        result = execute_routine(routine=routine, actor=request.user)
        return Response(result, status=status.HTTP_200_OK)
