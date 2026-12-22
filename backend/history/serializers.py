"""Serializers for DeviceLog and EnergyRecord."""
from rest_framework import serializers

from .models import DeviceLog, EnergyRecord


class DeviceLogSerializer(serializers.ModelSerializer):
    owner_username = serializers.CharField(source="owner.username", read_only=True)
    actor_username = serializers.CharField(source="actor.username", read_only=True, default="System")

    class Meta:
        model = DeviceLog
        fields = [
            "id",
            "owner",
            "owner_username",
            "device",
            "device_name_snapshot",
            "room_name_snapshot",
            "actor",
            "actor_username",
            "source",
            "action",
            "previous_state",
            "new_state",
            "status",
            "error_detail",
            "created_at",
        ]


class EnergyRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = EnergyRecord
        fields = [
            "id",
            "device",
            "device_name_snapshot",
            "room",
            "room_name_snapshot",
            "period_start",
            "period_end",
            "power_watts",
            "duration_hours",
            "energy_kwh",
            "tariff_per_kwh",
            "estimated_cost",
            "calculation_source",
            "created_at",
        ]
