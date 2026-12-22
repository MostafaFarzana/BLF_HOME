"""Serializers for Rooms, DeviceCategories, Devices, DeviceSettings, and Control actions."""
from django.utils.text import slugify
from rest_framework import serializers

from .models import Device, DeviceCategory, DeviceSettings, Room
from .services import ensure_default_device_settings, get_default_state, validate_device_parameters, DeviceControlError


class DeviceCategorySerializer(serializers.ModelSerializer):
    device_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = DeviceCategory
        fields = [
            "id",
            "name",
            "slug",
            "icon",
            "description",
            "default_power_watts",
            "supported_device_type",
            "is_active",
            "device_count",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]
        extra_kwargs = {"slug": {"required": False}}

    def validate(self, attrs):
        if not attrs.get("slug") and attrs.get("name"):
            attrs["slug"] = slugify(attrs["name"])
        return attrs


class RoomSerializer(serializers.ModelSerializer):
    device_count = serializers.IntegerField(read_only=True, default=0)
    active_device_count = serializers.IntegerField(read_only=True, default=0)
    offline_device_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Room
        fields = [
            "id",
            "name",
            "description",
            "room_type",
            "icon",
            "floor",
            "device_count",
            "active_device_count",
            "offline_device_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value: str) -> str:
        name = value.strip()
        if not name:
            raise serializers.ValidationError("Room name cannot be empty.")
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            qs = Room.objects.filter(owner=request.user, name__iexact=name)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError("You already have a room with this name.")
        return name


class DeviceSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeviceSettings
        fields = [
            "id",
            "min_allowed_value",
            "max_allowed_value",
            "auto_off_minutes",
            "supports_color",
            "supports_oscillation",
            "eco_mode_enabled",
            "custom_config",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_at"]


class DeviceSerializer(serializers.ModelSerializer):
    room_name = serializers.CharField(source="room.name", read_only=True)
    room_type = serializers.CharField(source="room.room_type", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_icon = serializers.CharField(source="category.icon", read_only=True)
    device_settings = DeviceSettingsSerializer(read_only=True)
    simulated = serializers.SerializerMethodField()

    class Meta:
        model = Device
        fields = [
            "id",
            "room",
            "room_name",
            "room_type",
            "category",
            "category_name",
            "category_icon",
            "name",
            "device_type",
            "is_on",
            "connection_status",
            "power_rating_watts",
            "current_state",
            "is_favorite",
            "last_turned_on_at",
            "last_updated_at",
            "created_at",
            "device_settings",
            "simulated",
        ]
        read_only_fields = ["id", "last_turned_on_at", "last_updated_at", "created_at", "simulated"]

    def get_simulated(self, obj) -> bool:
        return True

    def validate_room(self, room: Room) -> Room:
        request = self.context.get("request")
        if request and room.owner_id != request.user.id:
            raise serializers.ValidationError("You can only assign devices to your own rooms.")
        return room

    def validate_power_rating_watts(self, value):
        if value < 0:
            raise serializers.ValidationError("Power rating must be greater than or equal to 0 watts.")
        return value

    def validate(self, attrs):
        device_type = attrs.get("device_type") or (self.instance.device_type if self.instance else Device.DeviceType.OTHER)
        state = attrs.get("current_state")
        if state is not None:
            try:
                validated_state = validate_device_parameters(device_type, state)
                attrs["current_state"] = {**get_default_state(device_type), **validated_state}
            except DeviceControlError as exc:
                raise serializers.ValidationError({"current_state": exc.message})
        return attrs

    def create(self, validated_data):
        device_type = validated_data.get("device_type", Device.DeviceType.OTHER)
        if not validated_data.get("current_state"):
            validated_data["current_state"] = get_default_state(device_type)
        if validated_data.get("is_on"):
            from django.utils import timezone

            validated_data["last_turned_on_at"] = timezone.now()
        device = super().create(validated_data)
        ensure_default_device_settings(device)
        return device


class DeviceControlSerializer(serializers.Serializer):
    is_on = serializers.BooleanField(required=False)
    toggle = serializers.BooleanField(required=False, default=False)
    state = serializers.DictField(required=False)
    # Convenient top-level shortcuts for Web & Kotlin Android Voice clients
    brightness = serializers.IntegerField(required=False)
    color_temp = serializers.IntegerField(required=False)
    color = serializers.CharField(required=False)
    speed = serializers.IntegerField(required=False)
    oscillation = serializers.BooleanField(required=False)
    temperature = serializers.FloatField(required=False)
    mode = serializers.CharField(required=False)
    fan_speed = serializers.CharField(required=False)


class SimulateConnectionSerializer(serializers.Serializer):
    connection_status = serializers.ChoiceField(
        choices=Device.ConnectionStatus.choices,
        required=False,
    )


class BulkControlSerializer(serializers.Serializer):
    device_ids = serializers.ListField(
        child=serializers.IntegerField(),
        allow_empty=False,
    )
    action = serializers.ChoiceField(choices=["TURN_ON", "TURN_OFF", "TOGGLE"])
