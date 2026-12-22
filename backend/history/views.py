"""
Views for Activity History, Energy Analytics, CSV Exports, and Dashboard Summary.
All energy values are explicitly labeled as Simulated Estimates.
"""
import csv
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from devices.models import Device, Room
from devices.serializers import DeviceSerializer, RoomSerializer
from schedules.models import Schedule, ScheduleExecution, SmartRoutine
from schedules.serializers import ScheduleSerializer, SmartRoutineSerializer
from users.models import DEFAULT_DASHBOARD_PREFERENCES, Notification, UserSettings

from .models import DeviceLog, EnergyRecord
from .serializers import DeviceLogSerializer

FORMULA_TEXT = "Estimated energy (kWh) = Power (W) × Operating time (hours) ÷ 1,000"


def _get_user_settings(user) -> UserSettings:
    obj, _ = UserSettings.objects.get_or_create(
        user=user,
        defaults={"dashboard_preferences": DEFAULT_DASHBOARD_PREFERENCES.copy()},
    )
    return obj


def _estimate_active_sessions(user, tariff: Decimal, now=None) -> list[dict]:
    """Compute ongoing simulated energy consumption for devices currently ON."""
    current = now or timezone.now()
    active_devices = Device.objects.filter(
        room__owner=user, is_on=True, last_turned_on_at__isnull=False
    ).select_related("room", "category")
    estimates = []
    for dev in active_devices:
        elapsed_sec = max(0.0, (current - dev.last_turned_on_at).total_seconds())
        hours = Decimal(str(elapsed_sec)) / Decimal("3600")
        watts = Decimal(str(dev.power_rating_watts))
        kwh = watts * hours / Decimal("1000")
        cost = kwh * tariff
        estimates.append(
            {
                "device_id": dev.id,
                "device_name": dev.name,
                "room_id": dev.room_id,
                "room_name": dev.room.name,
                "category_name": dev.category.name if dev.category else "Other",
                "power_watts": float(watts),
                "hours": float(round(hours, 4)),
                "energy_kwh": float(round(kwh, 6)),
                "estimated_cost": float(round(cost, 4)),
            }
        )
    return estimates


def _filtered_history_qs(request):
    qs = DeviceLog.objects.filter(owner=request.user).select_related("actor", "device").order_by("-created_at")
    params = request.query_params
    if params.get("device"):
        qs = qs.filter(device_id=params["device"])
    if params.get("source"):
        qs = qs.filter(source=params["source"])
    if params.get("status"):
        qs = qs.filter(status=params["status"])
    if params.get("date_from"):
        qs = qs.filter(created_at__date__gte=params["date_from"])
    if params.get("date_to"):
        qs = qs.filter(created_at__date__lte=params["date_to"])
    if params.get("search"):
        term = params["search"].strip()
        qs = qs.filter(
            Q(device_name_snapshot__icontains=term)
            | Q(room_name_snapshot__icontains=term)
            | Q(action__icontains=term)
            | Q(error_detail__icontains=term)
        )
    return qs


class HistoryListView(generics.ListAPIView):
    """Paginated activity history scoped strictly to the authenticated user."""

    serializer_class = DeviceLogSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _filtered_history_qs(self.request)


class HistoryExportCSVView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["History"])
    def get(self, request):
        qs = _filtered_history_qs(request)[:2000]
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="smarthome_activity_history.csv"'
        writer = csv.writer(response)
        writer.writerow(["Timestamp (UTC)", "Device", "Room", "Source", "Action", "Status", "Actor", "Error Detail"])
        for log in qs:
            writer.writerow(
                [
                    log.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    log.device_name_snapshot,
                    log.room_name_snapshot,
                    log.source,
                    log.action,
                    log.status,
                    log.actor.username if log.actor else "System",
                    log.error_detail,
                ]
            )
        return response


class EnergySummaryView(APIView):
    """Aggregated simulated energy analytics with room, device, category breakdowns & formula metadata."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[
            OpenApiParameter("period", str, description="daily | weekly | monthly (default: weekly)"),
        ],
        tags=["Energy"],
    )
    def get(self, request):
        period = (request.query_params.get("period") or "weekly").lower()
        days_map = {"daily": 1, "weekly": 7, "monthly": 30}
        window_days = days_map.get(period, 7)

        now = timezone.now()
        period_start = now - timedelta(days=window_days)
        prev_start = period_start - timedelta(days=window_days)

        user_settings = _get_user_settings(request.user)
        tariff = Decimal(str(user_settings.electricity_tariff_per_kwh))

        current_qs = EnergyRecord.objects.filter(
            owner=request.user,
            period_end__gte=period_start,
            period_end__lte=now,
        ).select_related("device", "device__category", "room")

        prev_qs = EnergyRecord.objects.filter(
            owner=request.user,
            period_end__gte=prev_start,
            period_end__lt=period_start,
        )

        recorded_totals = current_qs.aggregate(
            total_kwh=Sum("energy_kwh"),
            total_cost=Sum("estimated_cost"),
            total_hours=Sum("duration_hours"),
        )
        prev_totals = prev_qs.aggregate(total_kwh=Sum("energy_kwh"))

        active_estimates = _estimate_active_sessions(request.user, tariff, now=now)
        active_kwh = sum(Decimal(str(e["energy_kwh"])) for e in active_estimates)
        active_cost = sum(Decimal(str(e["estimated_cost"])) for e in active_estimates)
        active_hours = sum(Decimal(str(e["hours"])) for e in active_estimates)

        total_kwh = (recorded_totals["total_kwh"] or Decimal("0")) + active_kwh
        total_cost = (recorded_totals["total_cost"] or Decimal("0")) + active_cost
        total_hours = (recorded_totals["total_hours"] or Decimal("0")) + active_hours
        prev_kwh = prev_totals["total_kwh"] or Decimal("0")

        if prev_kwh > 0:
            change_pct = float(round(((total_kwh - prev_kwh) / prev_kwh) * Decimal("100"), 1))
        else:
            change_pct = 0.0

        # Breakdown by Room
        room_map = defaultdict(lambda: {"room_name": "", "energy_kwh": Decimal("0"), "estimated_cost": Decimal("0")})
        # Breakdown by Device
        device_map = defaultdict(
            lambda: {"device_name": "", "room_name": "", "energy_kwh": Decimal("0"), "estimated_cost": Decimal("0"), "hours": Decimal("0")}
        )
        # Breakdown by Category
        cat_map = defaultdict(lambda: {"category_name": "", "energy_kwh": Decimal("0"), "estimated_cost": Decimal("0")})

        for rec in current_qs:
            rkey = rec.room_name_snapshot or "Unassigned"
            room_map[rkey]["room_name"] = rkey
            room_map[rkey]["energy_kwh"] += rec.energy_kwh
            room_map[rkey]["estimated_cost"] += rec.estimated_cost

            dkey = rec.device_name_snapshot or "Deleted Device"
            device_map[dkey]["device_name"] = dkey
            device_map[dkey]["room_name"] = rkey
            device_map[dkey]["energy_kwh"] += rec.energy_kwh
            device_map[dkey]["estimated_cost"] += rec.estimated_cost
            device_map[dkey]["hours"] += rec.duration_hours

            ckey = rec.device.category.name if rec.device and rec.device.category else "Other"
            cat_map[ckey]["category_name"] = ckey
            cat_map[ckey]["energy_kwh"] += rec.energy_kwh
            cat_map[ckey]["estimated_cost"] += rec.estimated_cost

        for est in active_estimates:
            rkey = est["room_name"]
            room_map[rkey]["room_name"] = rkey
            room_map[rkey]["energy_kwh"] += Decimal(str(est["energy_kwh"]))
            room_map[rkey]["estimated_cost"] += Decimal(str(est["estimated_cost"]))

            dkey = est["device_name"]
            device_map[dkey]["device_name"] = dkey
            device_map[dkey]["room_name"] = rkey
            device_map[dkey]["energy_kwh"] += Decimal(str(est["energy_kwh"]))
            device_map[dkey]["estimated_cost"] += Decimal(str(est["estimated_cost"]))
            device_map[dkey]["hours"] += Decimal(str(est["hours"]))

            ckey = est["category_name"]
            cat_map[ckey]["category_name"] = ckey
            cat_map[ckey]["energy_kwh"] += Decimal(str(est["energy_kwh"]))
            cat_map[ckey]["estimated_cost"] += Decimal(str(est["estimated_cost"]))

        by_room = sorted(
            [
                {
                    "room_name": v["room_name"],
                    "energy_kwh": float(round(v["energy_kwh"], 4)),
                    "estimated_cost": float(round(v["estimated_cost"], 4)),
                }
                for v in room_map.values()
            ],
            key=lambda x: x["energy_kwh"],
            reverse=True,
        )
        by_device = sorted(
            [
                {
                    "device_name": v["device_name"],
                    "room_name": v["room_name"],
                    "energy_kwh": float(round(v["energy_kwh"], 4)),
                    "estimated_cost": float(round(v["estimated_cost"], 4)),
                    "duration_hours": float(round(v["hours"], 2)),
                }
                for v in device_map.values()
            ],
            key=lambda x: x["energy_kwh"],
            reverse=True,
        )
        by_category = sorted(
            [
                {
                    "category_name": v["category_name"],
                    "energy_kwh": float(round(v["energy_kwh"], 4)),
                    "estimated_cost": float(round(v["estimated_cost"], 4)),
                }
                for v in cat_map.values()
            ],
            key=lambda x: x["energy_kwh"],
            reverse=True,
        )

        highest_device = by_device[0] if by_device else None
        insights = []
        if highest_device and highest_device["energy_kwh"] > 0:
            share = round((highest_device["energy_kwh"] / float(total_kwh)) * 100, 1) if total_kwh > 0 else 0
            insights.append(
                f"{highest_device['device_name']} accounts for {share}% of your estimated {period} consumption."
            )
        if change_pct > 10:
            insights.append(f"Estimated usage is up {change_pct}% compared to the previous {window_days}-day period.")
        elif change_pct < -5:
            insights.append(f"Great efficiency: estimated usage decreased by {abs(change_pct)}% vs the previous period.")
        if active_estimates:
            insights.append(f"{len(active_estimates)} active device(s) are currently accumulating simulated usage.")

        return Response(
            {
                "simulated": True,
                "label": "Estimated Consumption (Simulated)",
                "formula": FORMULA_TEXT,
                "period": period,
                "window_days": window_days,
                "currency_symbol": user_settings.currency_symbol,
                "tariff_per_kwh": float(tariff),
                "totals": {
                    "energy_kwh": float(round(total_kwh, 4)),
                    "estimated_cost": float(round(total_cost, 4)),
                    "duration_hours": float(round(total_hours, 2)),
                    "active_session_kwh": float(round(active_kwh, 4)),
                    "previous_period_kwh": float(round(prev_kwh, 4)),
                    "period_change_percent": change_pct,
                },
                "highest_consumer": highest_device,
                "by_room": by_room,
                "by_device": by_device,
                "by_category": by_category,
                "insights": insights,
            },
            status=status.HTTP_200_OK,
        )


class EnergyDailyView(APIView):
    """Daily time-series simulated energy estimates for Recharts visualizations."""

    permission_classes = [IsAuthenticated]

    @extend_schema(parameters=[OpenApiParameter("days", int, description="Number of days (default: 7)")], tags=["Energy"])
    def get(self, request):
        try:
            days = max(1, min(90, int(request.query_params.get("days", 7))))
        except ValueError:
            days = 7

        now = timezone.now()
        start_date = (now - timedelta(days=days - 1)).date()

        user_settings = _get_user_settings(request.user)
        tariff = Decimal(str(user_settings.electricity_tariff_per_kwh))

        qs = (
            EnergyRecord.objects.filter(owner=request.user, period_end__date__gte=start_date)
            .annotate(day=TruncDate("period_end"))
            .values("day")
            .annotate(
                energy_kwh=Sum("energy_kwh"),
                estimated_cost=Sum("estimated_cost"),
                duration_hours=Sum("duration_hours"),
            )
            .order_by("day")
        )
        day_lookup = {item["day"]: item for item in qs}

        active_estimates = _estimate_active_sessions(request.user, tariff, now=now)
        active_today_kwh = sum(Decimal(str(e["energy_kwh"])) for e in active_estimates)
        active_today_cost = sum(Decimal(str(e["estimated_cost"])) for e in active_estimates)

        series = []
        for i in range(days):
            d = start_date + timedelta(days=i)
            row = day_lookup.get(d)
            kwh = (row["energy_kwh"] if row else Decimal("0"))
            cost = (row["estimated_cost"] if row else Decimal("0"))
            hours = (row["duration_hours"] if row else Decimal("0"))
            if d == now.date():
                kwh += active_today_kwh
                cost += active_today_cost
            series.append(
                {
                    "date": str(d),
                    "label": d.strftime("%b %d"),
                    "energy_kwh": float(round(kwh, 4)),
                    "estimated_cost": float(round(cost, 4)),
                    "duration_hours": float(round(hours, 2)),
                }
            )

        return Response(
            {
                "simulated": True,
                "formula": FORMULA_TEXT,
                "currency_symbol": user_settings.currency_symbol,
                "days": days,
                "series": series,
            },
            status=status.HTTP_200_OK,
        )


class EnergyMonthlyView(APIView):
    """Monthly aggregated simulated energy estimates."""

    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Energy"])
    def get(self, request):
        user_settings = _get_user_settings(request.user)
        qs = (
            EnergyRecord.objects.filter(owner=request.user)
            .annotate(month=TruncMonth("period_end"))
            .values("month")
            .annotate(
                energy_kwh=Sum("energy_kwh"),
                estimated_cost=Sum("estimated_cost"),
                duration_hours=Sum("duration_hours"),
            )
            .order_by("month")
        )
        series = [
            {
                "month": item["month"].strftime("%Y-%m"),
                "label": item["month"].strftime("%b %Y"),
                "energy_kwh": float(round(item["energy_kwh"] or 0, 4)),
                "estimated_cost": float(round(item["estimated_cost"] or 0, 4)),
                "duration_hours": float(round(item["duration_hours"] or 0, 2)),
            }
            for item in qs
        ]
        return Response(
            {
                "simulated": True,
                "formula": FORMULA_TEXT,
                "currency_symbol": user_settings.currency_symbol,
                "series": series,
            },
            status=status.HTTP_200_OK,
        )


class EnergyExportCSVView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Energy"])
    def get(self, request):
        qs = EnergyRecord.objects.filter(owner=request.user).order_by("-period_end")[:2000]
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="smarthome_energy_estimates.csv"'
        writer = csv.writer(response)
        writer.writerow(
            [
                "Period Start (UTC)",
                "Period End (UTC)",
                "Device",
                "Room",
                "Power (W)",
                "Duration (Hours)",
                "Estimated Energy (kWh)",
                "Tariff/kWh",
                "Estimated Cost",
                "Source (Simulated)",
            ]
        )
        for rec in qs:
            writer.writerow(
                [
                    rec.period_start.strftime("%Y-%m-%d %H:%M:%S"),
                    rec.period_end.strftime("%Y-%m-%d %H:%M:%S"),
                    rec.device_name_snapshot,
                    rec.room_name_snapshot,
                    rec.power_watts,
                    rec.duration_hours,
                    rec.energy_kwh,
                    rec.tariff_per_kwh,
                    rec.estimated_cost,
                    rec.calculation_source,
                ]
            )
        return response


class DashboardSummaryView(APIView):
    """Aggregated home overview for the SmartHome Dashboard page."""

    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Dashboard"])
    def get(self, request):
        user = request.user
        now = timezone.now()
        user_settings = _get_user_settings(user)
        tariff = Decimal(str(user_settings.electricity_tariff_per_kwh))

        devices_qs = Device.objects.filter(room__owner=user).select_related("room", "category", "device_settings")
        total_devices = devices_qs.count()
        active_devices = devices_qs.filter(is_on=True).count()
        offline_devices_qs = devices_qs.filter(connection_status="OFFLINE")
        offline_count = offline_devices_qs.count()

        rooms_qs = (
            Room.objects.filter(owner=user)
            .annotate(
                device_count=Count("devices", distinct=True),
                active_device_count=Count("devices", filter=Q(devices__is_on=True), distinct=True),
                offline_device_count=Count(
                    "devices", filter=Q(devices__connection_status="OFFLINE"), distinct=True
                ),
            )
            .order_by("name")
        )

        favorite_devices = devices_qs.filter(is_favorite=True)[:8]
        upcoming_schedules = (
            Schedule.objects.filter(owner=user, is_enabled=True, next_execution_at__isnull=False)
            .select_related("device", "device__room")
            .order_by("next_execution_at")[:5]
        )
        routines = SmartRoutine.objects.filter(owner=user, is_active=True).prefetch_related("actions__device__room")[:6]
        recent_activity = DeviceLog.objects.filter(owner=user).select_related("actor", "device").order_by("-created_at")[:10]

        # Today's estimated energy + active session estimates
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        today_rec = EnergyRecord.objects.filter(owner=user, period_end__gte=today_start).aggregate(
            kwh=Sum("energy_kwh"), cost=Sum("estimated_cost")
        )
        active_estimates = _estimate_active_sessions(user, tariff, now=now)
        today_kwh = (today_rec["kwh"] or Decimal("0")) + sum(Decimal(str(e["energy_kwh"])) for e in active_estimates)
        today_cost = (today_rec["cost"] or Decimal("0")) + sum(Decimal(str(e["estimated_cost"])) for e in active_estimates)

        # Attention alerts
        alerts = []
        for dev in offline_devices_qs[:5]:
            alerts.append(
                {
                    "type": "OFFLINE_DEVICE",
                    "severity": "WARNING",
                    "title": f"{dev.name} is offline",
                    "message": f"Simulated connection unavailable in {dev.room.name}.",
                    "device_id": dev.id,
                }
            )
        recent_failed_execs = ScheduleExecution.objects.filter(
            schedule__owner=user,
            status="FAILED",
            started_at__gte=now - timedelta(hours=48),
        ).select_related("schedule")[:3]
        for ex in recent_failed_execs:
            alerts.append(
                {
                    "type": "SCHEDULE_FAILURE",
                    "severity": "ERROR",
                    "title": f"Schedule '{ex.schedule.name}' failed",
                    "message": ex.result_details,
                    "schedule_id": ex.schedule_id,
                }
            )

        unread_notifications = Notification.objects.filter(user=user, is_read=False).count()

        health_status = "HEALTHY"
        if offline_count > 0 or recent_failed_execs.exists():
            health_status = "ATTENTION_NEEDED"

        return Response(
            {
                "simulated_environment": True,
                "kpis": {
                    "total_rooms": rooms_qs.count(),
                    "total_devices": total_devices,
                    "active_devices": active_devices,
                    "standby_devices": total_devices - active_devices,
                    "offline_devices": offline_count,
                    "enabled_schedules": Schedule.objects.filter(owner=user, is_enabled=True).count(),
                    "today_energy_kwh": float(round(today_kwh, 4)),
                    "today_estimated_cost": float(round(today_cost, 4)),
                    "currency_symbol": user_settings.currency_symbol,
                    "unread_notifications": unread_notifications,
                },
                "home_health": {
                    "status": health_status,
                    "online_devices": total_devices - offline_count,
                    "offline_devices": offline_count,
                    "alert_count": len(alerts),
                    "alerts": alerts,
                },
                "favorite_devices": DeviceSerializer(favorite_devices, many=True).data,
                "rooms": RoomSerializer(rooms_qs, many=True).data,
                "routines": SmartRoutineSerializer(routines, many=True).data,
                "upcoming_schedules": ScheduleSerializer(upcoming_schedules, many=True).data,
                "recent_activity": DeviceLogSerializer(recent_activity, many=True).data,
            },
            status=status.HTTP_200_OK,
        )
