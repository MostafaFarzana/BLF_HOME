"""
DeviceLog and EnergyRecord models for auditability and simulated energy analytics.
Both models preserve snapshot names and use SET_NULL on device/room FKs so historical
records survive device deletion.
"""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from devices.models import Device, Room


class DeviceLog(models.Model):
    """Immutable audit log of device controls, schedule runs, auth, and admin events."""

    class Source(models.TextChoices):
        WEB_MANUAL = "WEB_MANUAL", "Web Manual"
        SCHEDULE = "SCHEDULE", "Schedule"
        ROUTINE = "ROUTINE", "Smart Routine"
        BULK_CONTROL = "BULK_CONTROL", "Bulk Control"
        SIMULATION = "SIMULATION", "Simulation"
        ADMIN = "ADMIN", "Admin Console"
        AUTH = "AUTH", "Authentication"

    class Status(models.TextChoices):
        SUCCESS = "SUCCESS", "Success"
        FAILED = "FAILED", "Failed"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="device_logs",
    )
    device = models.ForeignKey(
        Device,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="logs",
    )
    device_name_snapshot = models.CharField(max_length=100)
    room_name_snapshot = models.CharField(max_length=80, blank=True, default="")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="acted_logs",
    )
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.WEB_MANUAL, db_index=True)
    action = models.CharField(max_length=80, db_index=True)
    previous_state = models.JSONField(null=True, blank=True)
    new_state = models.JSONField(null=True, blank=True)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.SUCCESS, db_index=True)
    error_detail = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "history_device_log"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["owner", "-created_at"], name="idx_devlog_owner_dt"),
            models.Index(fields=["owner", "source", "status"], name="idx_devlog_owner_src_st"),
            models.Index(fields=["device", "-created_at"], name="idx_devlog_device_dt"),
        ]

    def __str__(self) -> str:
        return f"{self.device_name_snapshot}: {self.action} [{self.status}]"


class EnergyRecord(models.Model):
    """
    Simulated energy consumption record.
    Formula:
      energy_kwh = power_watts × duration_hours ÷ 1,000
      estimated_cost = energy_kwh × tariff_per_kwh
    """

    class CalculationSource(models.TextChoices):
        SIMULATED_SESSION = "SIMULATED_SESSION", "Simulated Session"
        SCHEDULED_RUN = "SCHEDULED_RUN", "Scheduled Run"
        DAILY_ROLLUP = "DAILY_ROLLUP", "Daily Rollup"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="energy_records",
    )
    device = models.ForeignKey(
        Device,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="energy_records",
    )
    device_name_snapshot = models.CharField(max_length=100)
    room = models.ForeignKey(
        Room,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="energy_records",
    )
    room_name_snapshot = models.CharField(max_length=80)
    period_start = models.DateTimeField(db_index=True)
    period_end = models.DateTimeField(db_index=True)
    power_watts = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    duration_hours = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    energy_kwh = models.DecimalField(
        max_digits=12,
        decimal_places=6,
        validators=[MinValueValidator(Decimal("0.000000"))],
    )
    tariff_per_kwh = models.DecimalField(
        max_digits=8,
        decimal_places=4,
        default=Decimal("0.1500"),
    )
    estimated_cost = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        default=Decimal("0.0000"),
    )
    calculation_source = models.CharField(
        max_length=25,
        choices=CalculationSource.choices,
        default=CalculationSource.SIMULATED_SESSION,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "history_energy_record"
        ordering = ["-period_end"]
        indexes = [
            models.Index(fields=["owner", "period_start", "period_end"], name="idx_energy_owner_period"),
            models.Index(fields=["device", "period_start"], name="idx_energy_device_start"),
            models.Index(fields=["room", "period_start"], name="idx_energy_room_start"),
        ]

    def __str__(self) -> str:
        return f"{self.device_name_snapshot}: {self.energy_kwh} kWh ({self.period_start.date()})"
