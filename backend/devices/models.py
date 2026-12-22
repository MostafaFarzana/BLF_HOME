"""
Room, DeviceCategory, Device, and DeviceSettings models for SmartHome.
Normalized to 3NF with explicit constraints, indexes, and deletion policies.
"""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Room(models.Model):
    """A physical or logical room belonging to a single user."""

    class RoomType(models.TextChoices):
        LIVING_ROOM = "LIVING_ROOM", "Living Room"
        BEDROOM = "BEDROOM", "Bedroom"
        KITCHEN = "KITCHEN", "Kitchen"
        BATHROOM = "BATHROOM", "Bathroom"
        OFFICE = "OFFICE", "Office"
        GARAGE = "GARAGE", "Garage"
        OUTDOOR = "OUTDOOR", "Outdoor"
        OTHER = "OTHER", "Other"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="rooms",
    )
    name = models.CharField(max_length=80)
    description = models.TextField(blank=True, default="")
    room_type = models.CharField(
        max_length=20,
        choices=RoomType.choices,
        default=RoomType.OTHER,
        db_index=True,
    )
    icon = models.CharField(max_length=40, default="Home")
    floor = models.CharField(max_length=30, default="Ground Floor")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "devices_room"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "name"],
                name="uq_room_owner_name",
            )
        ]
        indexes = [
            models.Index(fields=["owner", "room_type"], name="idx_room_owner_type"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.owner.username})"


class DeviceCategory(models.Model):
    """Reusable catalog of device categories managed by administrators."""

    class SupportedType(models.TextChoices):
        LIGHT = "LIGHT", "Smart Light"
        FAN = "FAN", "Smart Fan"
        AC = "AC", "Air Conditioner"
        SMART_PLUG = "SMART_PLUG", "Smart Plug"
        OTHER = "OTHER", "Other Device"

    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=60, unique=True)
    icon = models.CharField(max_length=40, default="Cpu")
    description = models.TextField(blank=True, default="")
    default_power_watts = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("10.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    supported_device_type = models.CharField(
        max_length=20,
        choices=SupportedType.choices,
        default=SupportedType.OTHER,
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "devices_device_category"
        verbose_name_plural = "Device categories"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(default_power_watts__gte=0),
                name="chk_category_default_power_nonneg",
            )
        ]

    def __str__(self) -> str:
        return self.name


class Device(models.Model):
    """Simulated IoT device assigned to a user's Room and a DeviceCategory."""

    class DeviceType(models.TextChoices):
        LIGHT = "LIGHT", "Smart Light"
        FAN = "FAN", "Smart Fan"
        AC = "AC", "Air Conditioner"
        SMART_PLUG = "SMART_PLUG", "Smart Plug"
        OTHER = "OTHER", "Other Device"

    class ConnectionStatus(models.TextChoices):
        ONLINE = "ONLINE", "Online"
        OFFLINE = "OFFLINE", "Offline"

    room = models.ForeignKey(
        Room,
        on_delete=models.PROTECT,
        related_name="devices",
    )
    category = models.ForeignKey(
        DeviceCategory,
        on_delete=models.PROTECT,
        related_name="devices",
    )
    name = models.CharField(max_length=100)
    device_type = models.CharField(
        max_length=20,
        choices=DeviceType.choices,
        default=DeviceType.OTHER,
        db_index=True,
    )
    is_on = models.BooleanField(default=False, db_index=True)
    connection_status = models.CharField(
        max_length=10,
        choices=ConnectionStatus.choices,
        default=ConnectionStatus.ONLINE,
        db_index=True,
    )
    power_rating_watts = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("10.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    current_state = models.JSONField(default=dict, blank=True)
    is_favorite = models.BooleanField(default=False, db_index=True)
    last_turned_on_at = models.DateTimeField(null=True, blank=True)
    last_updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "devices_device"
        ordering = ["-is_favorite", "name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(power_rating_watts__gte=0),
                name="chk_device_power_nonneg",
            )
        ]
        indexes = [
            models.Index(fields=["room", "device_type"], name="idx_device_room_type"),
            models.Index(fields=["connection_status", "is_on"], name="idx_device_conn_on"),
            models.Index(fields=["is_favorite"], name="idx_device_fav"),
        ]

    @property
    def owner(self):
        return self.room.owner

    def __str__(self) -> str:
        return f"{self.name} ({self.device_type}) - {self.room.name}"


class DeviceSettings(models.Model):
    """Typed hardware/simulation configuration linked 1-to-1 with a Device."""

    device = models.OneToOneField(
        Device,
        on_delete=models.CASCADE,
        related_name="device_settings",
    )
    min_allowed_value = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    max_allowed_value = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    auto_off_minutes = models.PositiveIntegerField(null=True, blank=True)
    supports_color = models.BooleanField(default=False)
    supports_oscillation = models.BooleanField(default=False)
    eco_mode_enabled = models.BooleanField(default=False)
    custom_config = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "devices_device_settings"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(auto_off_minutes__isnull=True) | models.Q(auto_off_minutes__gt=0),
                name="chk_dev_settings_auto_off_pos",
            )
        ]

    def __str__(self) -> str:
        return f"Settings for {self.device.name}"
