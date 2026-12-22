from django.contrib import admin

from .models import DeviceLog, EnergyRecord


@admin.register(DeviceLog)
class DeviceLogAdmin(admin.ModelAdmin):
    list_display = ("device_name_snapshot", "room_name_snapshot", "owner", "source", "action", "status", "created_at")
    list_filter = ("source", "status")
    search_fields = ("device_name_snapshot", "action", "owner__username")


@admin.register(EnergyRecord)
class EnergyRecordAdmin(admin.ModelAdmin):
    list_display = ("device_name_snapshot", "room_name_snapshot", "owner", "energy_kwh", "estimated_cost", "period_end")
    list_filter = ("calculation_source",)
