"""Views for Rooms, DeviceCategories, Devices, Control, Bulk Actions, and Admin Categories."""
from django.db import transaction
from django.db.models import Count, Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from users.models import Notification
from users.permissions import IsAdminRole, IsOwner

from .models import Device, DeviceCategory, Room
from .serializers import (
    BulkControlSerializer,
    DeviceCategorySerializer,
    DeviceControlSerializer,
    DeviceSerializer,
    RoomSerializer,
    SimulateConnectionSerializer,
)
from .services import DeviceControlError, apply_device_control


class DeviceCategoryListView(generics.ListAPIView):
    """Public-to-authenticated list of active device categories."""

    serializer_class = DeviceCategorySerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return (
            DeviceCategory.objects.filter(is_active=True)
            .annotate(device_count=Count("devices"))
            .order_by("name")
        )


class AdminDeviceCategoryViewSet(viewsets.ModelViewSet):
    """Full CRUD for reusable DeviceCategory records (strictly ADMIN only)."""

    serializer_class = DeviceCategorySerializer
    permission_classes = [IsAuthenticated, IsAdminRole]
    search_fields = ["name", "slug", "description"]
    filterset_fields = ["is_active", "supported_device_type"]

    def get_queryset(self):
        return DeviceCategory.objects.annotate(device_count=Count("devices")).order_by("name")

    def destroy(self, request, *args, **kwargs):
        category = self.get_object()
        if category.devices.exists():
            return Response(
                {
                    "error": "conflict",
                    "detail": (
                        f"Cannot delete category '{category.name}' because {category.devices.count()} "
                        "device(s) currently reference it. Disable it instead."
                    ),
                },
                status=status.HTTP_409_CONFLICT,
            )
        return super().destroy(request, *args, **kwargs)


class RoomViewSet(viewsets.ModelViewSet):
    """
    User-scoped Room CRUD.
    Deletion Policy:
      - Default: blocks deletion with 409 Conflict if devices are still assigned.
      - `?mode=reassign&target_room_id=<id>`: moves devices to another owned room, then deletes.
      - `?mode=cascade`: deletes devices (preserving DeviceLog snapshots via SET_NULL), then deletes room.
    """

    serializer_class = RoomSerializer
    permission_classes = [IsAuthenticated, IsOwner]
    filterset_fields = ["room_type"]
    search_fields = ["name", "description", "floor"]
    ordering_fields = ["name", "created_at", "room_type"]

    def get_queryset(self):
        return (
            Room.objects.filter(owner=self.request.user)
            .annotate(
                device_count=Count("devices", distinct=True),
                active_device_count=Count("devices", filter=Q(devices__is_on=True), distinct=True),
                offline_device_count=Count(
                    "devices", filter=Q(devices__connection_status="OFFLINE"), distinct=True
                ),
            )
            .order_by("name")
        )

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @extend_schema(
        parameters=[
            OpenApiParameter("mode", str, description="Deletion mode for non-empty room: 'reassign' or 'cascade'"),
            OpenApiParameter("target_room_id", int, description="Target room ID when mode=reassign"),
        ],
        tags=["Rooms"],
    )
    def destroy(self, request, *args, **kwargs):
        room = self.get_object()
        device_count = room.devices.count()

        if device_count > 0:
            mode = (request.query_params.get("mode") or "").strip().lower()
            if mode == "reassign":
                target_id = request.query_params.get("target_room_id")
                if not target_id:
                    return Response(
                        {"error": "validation_error", "detail": "target_room_id is required when mode=reassign."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                target_room = Room.objects.filter(pk=target_id, owner=request.user).exclude(pk=room.pk).first()
                if not target_room:
                    return Response(
                        {"error": "validation_error", "detail": "Target room not found or not owned by you."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                with transaction.atomic():
                    room.devices.update(room=target_room)
                    room.delete()
                return Response(
                    {"message": f"Reassigned {device_count} device(s) to '{target_room.name}' and deleted room."},
                    status=status.HTTP_200_OK,
                )

            if mode == "cascade":
                with transaction.atomic():
                    # DeviceLog and EnergyRecord use SET_NULL so audit snapshots are preserved
                    room.devices.all().delete()
                    room.delete()
                return Response(
                    {"message": f"Deleted room and {device_count} device(s). Historical audit logs were preserved."},
                    status=status.HTTP_200_OK,
                )

            return Response(
                {
                    "error": "room_not_empty",
                    "detail": (
                        f"Cannot delete room '{room.name}' while {device_count} device(s) are assigned to it. "
                        "Use ?mode=reassign&target_room_id=<id> or ?mode=cascade to proceed."
                    ),
                    "device_count": device_count,
                },
                status=status.HTTP_409_CONFLICT,
            )

        room.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class DeviceViewSet(viewsets.ModelViewSet):
    """User-scoped Device CRUD, simulated control, connection toggle, bulk actions, and history."""

    serializer_class = DeviceSerializer
    permission_classes = [IsAuthenticated, IsOwner]
    filterset_fields = ["room", "category", "device_type", "is_on", "connection_status", "is_favorite"]
    search_fields = ["name", "room__name", "category__name"]
    ordering_fields = ["name", "created_at", "last_updated_at", "power_rating_watts", "is_favorite"]

    def get_queryset(self):
        return (
            Device.objects.filter(room__owner=self.request.user)
            .select_related("room", "room__owner", "category", "device_settings")
            .order_by("-is_favorite", "name")
        )

    @extend_schema(request=DeviceControlSerializer, responses={200: DeviceSerializer}, tags=["Devices"])
    @action(detail=True, methods=["post"], url_path="control")
    def control(self, request, pk=None):
        device = self.get_object()
        serializer = DeviceControlSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = apply_device_control(
                device=device,
                actor=request.user,
                payload=serializer.validated_data,
                source="WEB_MANUAL",
            )
        except DeviceControlError as exc:
            return Response(
                {"error": exc.code, "detail": exc.message},
                status=exc.http_status,
            )

        updated_device = Device.objects.select_related("room", "category", "device_settings").get(
            pk=result["device"].pk
        )
        return Response(
            {
                "message": "Simulated device command executed successfully.",
                "simulated": True,
                "device": DeviceSerializer(updated_device).data,
                "previous_state": result["previous_state"],
                "new_state": result["new_state"],
                "energy_recorded_kwh": str(result["energy_record"].energy_kwh) if result["energy_record"] else None,
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(request=SimulateConnectionSerializer, responses={200: DeviceSerializer}, tags=["Devices"])
    @action(detail=True, methods=["post"], url_path="simulate-connection")
    def simulate_connection(self, request, pk=None):
        device = self.get_object()
        serializer = SimulateConnectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data.get("connection_status")
        if not new_status:
            new_status = (
                Device.ConnectionStatus.OFFLINE
                if device.connection_status == Device.ConnectionStatus.ONLINE
                else Device.ConnectionStatus.ONLINE
            )
        prev_status = device.connection_status
        device.connection_status = new_status
        device.save(update_fields=["connection_status", "last_updated_at"])

        from history.models import DeviceLog

        DeviceLog.objects.create(
            owner=request.user,
            device=device,
            device_name_snapshot=device.name,
            room_name_snapshot=device.room.name,
            actor=request.user,
            source=DeviceLog.Source.SIMULATION,
            action=f"SIMULATE_{new_status}",
            previous_state={"connection_status": prev_status},
            new_state={"connection_status": new_status},
            status=DeviceLog.Status.SUCCESS,
        )

        if new_status == Device.ConnectionStatus.OFFLINE:
            Notification.objects.create(
                user=request.user,
                title=f"{device.name} Went Offline (Simulated)",
                message=f"Simulated connection dropped for '{device.name}' in {device.room.name}.",
                level=Notification.Level.WARNING,
                category=Notification.Category.DEVICE_OFFLINE,
            )

        return Response(
            {
                "message": f"Simulated connection status updated to {new_status}.",
                "device": DeviceSerializer(device).data,
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(request=BulkControlSerializer, tags=["Devices"])
    @action(detail=False, methods=["post"], url_path="bulk-control")
    def bulk_control(self, request):
        serializer = BulkControlSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        device_ids = serializer.validated_data["device_ids"]
        action_type = serializer.validated_data["action"]

        devices = list(
            Device.objects.filter(pk__in=device_ids, room__owner=request.user).select_related("room", "room__owner")
        )
        results = []
        succeeded = 0
        failed = 0

        for device in devices:
            payload = {"is_on": True} if action_type == "TURN_ON" else {"is_on": False} if action_type == "TURN_OFF" else {"toggle": True}
            try:
                apply_device_control(
                    device=device,
                    actor=request.user,
                    payload=payload,
                    source="BULK_CONTROL",
                    action_label=f"BULK_{action_type}",
                )
                succeeded += 1
                results.append({"device_id": device.id, "name": device.name, "status": "SUCCESS"})
            except DeviceControlError as exc:
                failed += 1
                results.append({"device_id": device.id, "name": device.name, "status": "FAILED", "detail": exc.message})

        return Response(
            {
                "summary": {"requested": len(device_ids), "matched": len(devices), "succeeded": succeeded, "failed": failed},
                "results": results,
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(tags=["Devices"])
    @action(detail=True, methods=["get"], url_path="history")
    def history(self, request, pk=None):
        device = self.get_object()
        from history.models import DeviceLog
        from history.serializers import DeviceLogSerializer

        qs = DeviceLog.objects.filter(owner=request.user, device=device).select_related("actor", "device").order_by("-created_at")
        page = self.paginate_queryset(qs)
        if page is not None:
            ser = DeviceLogSerializer(page, many=True)
            return self.get_paginated_response(ser.data)
        return Response(DeviceLogSerializer(qs, many=True).data)
