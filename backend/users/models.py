"""
Users, UserSettings, and Notification models for SmartHome.
Normalized to 3NF with enforced role/is_staff synchronization and indexes.
"""
from decimal import Decimal

from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from django.db import models


DEFAULT_DASHBOARD_PREFERENCES = {
    "widgets": [
        {"id": "kpis", "label": "KPI Summary Cards", "visible": True, "order": 0},
        {"id": "health", "label": "Home Health & Alerts", "visible": True, "order": 1},
        {"id": "routines", "label": "Smart Routines", "visible": True, "order": 2},
        {"id": "favorites", "label": "Favorite Devices", "visible": True, "order": 3},
        {"id": "rooms", "label": "Room Overview", "visible": True, "order": 4},
        {"id": "energy", "label": "7-Day Energy Snapshot", "visible": True, "order": 5},
        {"id": "activity", "label": "Recent Activity Feed", "visible": True, "order": 6},
    ]
}


class User(AbstractUser):
    """Custom user model with unique email and explicit RBAC role."""

    class Role(models.TextChoices):
        USER = "USER", "Normal User"
        ADMIN = "ADMIN", "Administrator"

    email = models.EmailField(max_length=100, unique=True)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.USER,
        db_index=True,
    )
    phone_number = models.CharField(max_length=30, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "users_user"
        ordering = ["-date_joined"]
        indexes = [
            models.Index(fields=["role", "is_active"], name="idx_user_role_active"),
            models.Index(fields=["email"], name="idx_user_email"),
        ]

    def save(self, *args, **kwargs):
        # Enforce consistent sync between role, is_staff, and is_superuser
        if self.is_superuser:
            self.role = self.Role.ADMIN
            self.is_staff = True
        elif self.role == self.Role.ADMIN:
            self.is_staff = True
        else:
            self.is_staff = False
        super().save(*args, **kwargs)

    @property
    def is_admin_role(self) -> bool:
        return self.role == self.Role.ADMIN or self.is_superuser

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"


class UserSettings(models.Model):
    """1-to-1 per-user appearance, regional, tariff, notification, and dashboard preferences."""

    class Theme(models.TextChoices):
        DARK = "dark", "Dark"
        LIGHT = "light", "Light"

    class TemperatureUnit(models.TextChoices):
        CELSIUS = "C", "Celsius (°C)"
        FAHRENHEIT = "F", "Fahrenheit (°F)"

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="settings",
    )
    theme = models.CharField(
        max_length=10,
        choices=Theme.choices,
        default=Theme.DARK,
    )
    timezone = models.CharField(max_length=64, default="UTC")
    temperature_unit = models.CharField(
        max_length=1,
        choices=TemperatureUnit.choices,
        default=TemperatureUnit.CELSIUS,
    )
    currency_symbol = models.CharField(max_length=8, default="$")
    electricity_tariff_per_kwh = models.DecimalField(
        max_digits=8,
        decimal_places=4,
        default=Decimal("0.1500"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    notify_schedule_runs = models.BooleanField(default=True)
    notify_offline_alerts = models.BooleanField(default=True)
    notify_security_events = models.BooleanField(default=True)
    dashboard_preferences = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "users_user_settings"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(electricity_tariff_per_kwh__gte=0),
                name="chk_user_settings_tariff_nonneg",
            )
        ]

    def save(self, *args, **kwargs):
        if not self.dashboard_preferences:
            self.dashboard_preferences = DEFAULT_DASHBOARD_PREFERENCES.copy()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"Settings for {self.user.username}"


class Notification(models.Model):
    """Per-user Notification Center record for schedule runs, offline alerts, and security events."""

    class Level(models.TextChoices):
        INFO = "INFO", "Info"
        SUCCESS = "SUCCESS", "Success"
        WARNING = "WARNING", "Warning"
        ERROR = "ERROR", "Error"

    class Category(models.TextChoices):
        SCHEDULE = "SCHEDULE", "Schedule"
        DEVICE_OFFLINE = "DEVICE_OFFLINE", "Device Offline"
        SECURITY = "SECURITY", "Security"
        SYSTEM = "SYSTEM", "System"

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    title = models.CharField(max_length=120)
    message = models.TextField()
    level = models.CharField(
        max_length=15,
        choices=Level.choices,
        default=Level.INFO,
    )
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.SYSTEM,
    )
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "users_notification"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "is_read", "-created_at"], name="idx_notif_user_read_dt"),
        ]

    def __str__(self) -> str:
        return f"[{self.level}] {self.title} -> {self.user.username}"
