"""Serializers for Schedules, ScheduleExecutions, SmartRoutines, and RoutineActions."""
from zoneinfo import available_timezones

from rest_framework import serializers

from devices.models import Device
from devices.services import DeviceControlError, validate_device_parameters

from .models import RoutineAction, Schedule, ScheduleExecution, SmartRoutine
from .services import compute_next_execution


class ScheduleExecutionSerializer(serializers.ModelSerializer):
    schedule_name = serializers.CharField(source="schedule.name", read_only=True)
    device_name = serializers.CharField(source="schedule.device.name", read_only=True)
    room_name = serializers.CharField(source="schedule.device.room.name", read_only=True)

    class Meta:
        model = ScheduleExecution
        fields = [
            "id",
            "schedule",
            "schedule_name",
            "device_name",
            "room_name",
            "execution_key",
            "triggered_by",
            "started_at",
            "completed_at",
            "status",
            "result_details",
            "previous_state",
            "new_state",
        ]


class ScheduleSerializer(serializers.ModelSerializer):
    device_name = serializers.CharField(source="device.name", read_only=True)
    device_type = serializers.CharField(source="device.device_type", read_only=True)
    room_name = serializers.CharField(source="device.room.name", read_only=True)
    device_connection_status = serializers.CharField(source="device.connection_status", read_only=True)

    class Meta:
        model = Schedule
        fields = [
            "id",
            "device",
            "device_name",
            "device_type",
            "room_name",
            "device_connection_status",
            "name",
            "action",
            "action_parameters",
            "timezone",
            "recurrence_type",
            "days_of_week",
            "scheduled_time",
            "start_date",
            "end_date",
            "is_enabled",
            "next_execution_at",
            "last_execution_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "next_execution_at", "last_execution_at", "created_at", "updated_at"]

    def validate_device(self, device: Device) -> Device:
        request = self.context.get("request")
        if request and device.room.owner_id != request.user.id:
            raise serializers.ValidationError("You can only schedule actions on your own devices.")
        return device

    def validate_timezone(self, value: str) -> str:
        if value != "UTC" and value not in available_timezones():
            raise serializers.ValidationError(f"Unsupported timezone: '{value}'.")
        return value

    def validate(self, attrs):
        start_date = attrs.get("start_date") or (self.instance.start_date if self.instance else None)
        end_date = attrs.get("end_date") if "end_date" in attrs else (self.instance.end_date if self.instance else None)
        if start_date and end_date and end_date < start_date:
            raise serializers.ValidationError({"end_date": "end_date cannot be earlier than start_date."})

        recurrence = attrs.get("recurrence_type") or (self.instance.recurrence_type if self.instance else None)
        days = attrs.get("days_of_week") if "days_of_week" in attrs else (self.instance.days_of_week if self.instance else [])
        if recurrence == Schedule.Recurrence.WEEKLY:
            if not isinstance(days, list) or not days:
                raise serializers.ValidationError({"days_of_week": "Select at least one weekday (0-6) for WEEKLY recurrence."})
            for d in days:
                if isinstance(d, bool) or not isinstance(d, int) or not (0 <= d <= 6):
                    raise serializers.ValidationError({"days_of_week": "Weekday values must be integers between 0 (Mon) and 6 (Sun)."})

        device = attrs.get("device") or (self.instance.device if self.instance else None)
        action_params = attrs.get("action_parameters")
        if device and action_params:
            try:
                attrs["action_parameters"] = validate_device_parameters(device.device_type, action_params)
            except DeviceControlError as exc:
                raise serializers.ValidationError({"action_parameters": exc.message})

        return attrs

    def create(self, validated_data):
        schedule = super().create(validated_data)
        schedule.next_execution_at = compute_next_execution(schedule)
        schedule.save(update_fields=["next_execution_at"])
        return schedule

    def update(self, instance, validated_data):
        schedule = super().update(instance, validated_data)
        schedule.next_execution_at = compute_next_execution(schedule)
        schedule.save(update_fields=["next_execution_at"])
        return schedule


class RoutineActionSerializer(serializers.ModelSerializer):
    device_name = serializers.CharField(source="device.name", read_only=True)
    device_type = serializers.CharField(source="device.device_type", read_only=True)
    room_name = serializers.CharField(source="device.room.name", read_only=True)

    class Meta:
        model = RoutineAction
        fields = [
            "id",
            "device",
            "device_name",
            "device_type",
            "room_name",
            "order",
            "action",
            "action_parameters",
        ]


class SmartRoutineSerializer(serializers.ModelSerializer):
    actions = RoutineActionSerializer(many=True, required=False)

    class Meta:
        model = SmartRoutine
        fields = [
            "id",
            "name",
            "description",
            "icon",
            "is_active",
            "last_run_at",
            "actions",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "last_run_at", "created_at", "updated_at"]

    def validate_name(self, value: str) -> str:
        name = value.strip()
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            qs = SmartRoutine.objects.filter(owner=request.user, name__iexact=name)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError("You already have a routine with this name.")
        return name

    def validate_actions(self, actions_data):
        request = self.context.get("request")
        for idx, item in enumerate(actions_data):
            device = item.get("device")
            if request and device and device.room.owner_id != request.user.id:
                raise serializers.ValidationError(f"Action #{idx + 1}: device does not belong to your account.")
            params = item.get("action_parameters") or {}
            if device and params:
                try:
                    item["action_parameters"] = validate_device_parameters(device.device_type, params)
                except DeviceControlError as exc:
                    raise serializers.ValidationError(f"Action #{idx + 1}: {exc.message}")
        return actions_data

    def create(self, validated_data):
        actions_data = validated_data.pop("actions", [])
        routine = SmartRoutine.objects.create(**validated_data)
        for idx, action_item in enumerate(actions_data):
            order = action_item.pop("order", idx)
            RoutineAction.objects.create(routine=routine, order=order, **action_item)
        return routine

    def update(self, instance, validated_data):
        actions_data = validated_data.pop("actions", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if actions_data is not None:
            instance.actions.all().delete()
            for idx, action_item in enumerate(actions_data):
                order = action_item.pop("order", idx)
                RoutineAction.objects.create(routine=instance, order=order, **action_item)
        return instance
