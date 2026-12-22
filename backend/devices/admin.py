from django.contrib import admin

from .models import Device, DeviceCategory, DeviceSettings, Room


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "room_type", "floor", "created_at")
    list_filter = ("room_type",)
    search_fields = ("name", "owner__username")


@admin.register(DeviceCategory)
class DeviceCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "supported_device_type", "default_power_watts", "is_active")
    list_filter = ("supported_device_type", "is_active")


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ("name", "room", "category", "device_type", "is_on", "connection_status", "power_rating_watts")
    list_filter = ("device_type", "is_on", "connection_status", "is_favorite")
    search_fields = ("name", "room__name")


@admin.register(DeviceSettings)
class DeviceSettingsAdmin(admin.ModelAdmin):
    list_display = ("device", "min_allowed_value", "max_allowed_value", "auto_off_minutes", "eco_mode_enabled")
