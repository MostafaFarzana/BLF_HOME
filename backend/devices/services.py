"""
Authoritative Device Control, Simulation, Validation, and Energy Recording Service.

Formula:
  Estimated energy (kWh) = Power (W) × Operating time (hours) ÷ 1,000
  Estimated cost = Estimated energy (kWh) × user_settings.electricity_tariff_per_kwh
"""
import re
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone
from rest_framework import status

from users.models import DEFAULT_DASHBOARD_PREFERENCES, Notification, UserSettings

from .models import Device, DeviceSettings

HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
VALID_AC_MODES = {"cool", "heat", "dry", "fan", "auto"}
VALID_AC_FAN_SPEEDS = {"low", "medium", "high", "auto"}


class DeviceControlError(Exception):
    """Domain error raised when a device control command fails validation or connection checks."""

    def __init__(self, message: str, http_status: int = status.HTTP_400_BAD_REQUEST, code: str = "control_error"):
        super().__init__(message)
        self.message = message
        self.http_status = http_status
        self.code = code


def get_default_state(device_type: str) -> dict:
    """Return initial default state dictionary matching device_type schema."""
    if device_type == Device.DeviceType.LIGHT:
        return {"brightness": 80, "color_temp": 4000, "color": "#FFFFFF"}
    if device_type == Device.DeviceType.FAN:
        return {"speed": 3, "oscillation": False}
    if device_type == Device.DeviceType.AC:
        return {"temperature": 22, "mode": "cool", "fan_speed": "auto"}
    return {}


def ensure_default_device_settings(device: Device) -> DeviceSettings:
    """Create sensible DeviceSettings defaults for a newly created device."""
    defaults = {}
    if device.device_type == Device.DeviceType.LIGHT:
        defaults = {"min_allowed_value": Decimal("0"), "max_allowed_value": Decimal("100"), "supports_color": True}
    elif device.device_type == Device.DeviceType.FAN:
        defaults = {"min_allowed_value": Decimal("1"), "max_allowed_value": Decimal("5"), "supports_oscillation": True}
    elif device.device_type == Device.DeviceType.AC:
        defaults = {"min_allowed_value": Decimal("16"), "max_allowed_value": Decimal("30"), "eco_mode_enabled": True}
    obj, _ = DeviceSettings.objects.get_or_create(device=device, defaults=defaults)
    return obj


def validate_device_parameters(device_type: str, params: dict) -> dict:
    """
    Strictly validate type-specific control parameters.
    Raises DeviceControlError(400) for out-of-range or invalid values.
    """
    if not isinstance(params, dict):
        raise DeviceControlError("Control parameters must be a JSON object.", status.HTTP_400_BAD_REQUEST)

    cleaned: dict = {}

    if device_type == Device.DeviceType.LIGHT:
        if "brightness" in params and params["brightness"] is not None:
            val = params["brightness"]
            if isinstance(val, bool) or not isinstance(val, (int, float)) or int(val) != val:
                raise DeviceControlError("Light brightness must be an integer between 0 and 100.")
            val_int = int(val)
            if not (0 <= val_int <= 100):
                raise DeviceControlError("Light brightness must be between 0 and 100.")
            cleaned["brightness"] = val_int

        if "color_temp" in params and params["color_temp"] is not None:
            val = params["color_temp"]
            if isinstance(val, bool) or not isinstance(val, (int, float)) or int(val) != val:
                raise DeviceControlError("Light color_temp must be an integer between 2000 and 6500 Kelvin.")
            val_int = int(val)
            if not (2000 <= val_int <= 6500):
                raise DeviceControlError("Light color_temp must be between 2000 and 6500 Kelvin.")
            cleaned["color_temp"] = val_int

        if "color" in params and params["color"] is not None:
            color = str(params["color"]).strip()
            if not HEX_COLOR_RE.match(color):
                raise DeviceControlError("Light color must be a valid #RRGGBB hex string.")
            cleaned["color"] = color.upper()

    elif device_type == Device.DeviceType.FAN:
        if "speed" in params and params["speed"] is not None:
            val = params["speed"]
            if isinstance(val, bool) or not isinstance(val, (int, float)) or int(val) != val:
                raise DeviceControlError("Fan speed must be an integer between 1 and 5.")
            val_int = int(val)
            if not (1 <= val_int <= 5):
                raise DeviceControlError("Fan speed must be between 1 and 5.")
            cleaned["speed"] = val_int

        if "oscillation" in params and params["oscillation"] is not None:
            if not isinstance(params["oscillation"], bool):
                raise DeviceControlError("Fan oscillation must be a boolean.")
            cleaned["oscillation"] = params["oscillation"]

    elif device_type == Device.DeviceType.AC:
        if "temperature" in params and params["temperature"] is not None:
            val = params["temperature"]
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                raise DeviceControlError("AC temperature must be a number between 16 and 30 °C.")
            val_float = round(float(val), 1)
            if not (16.0 <= val_float <= 30.0):
                raise DeviceControlError("AC temperature must be between 16 and 30 °C.")
            cleaned["temperature"] = int(val_float) if val_float.is_integer() else val_float

        if "mode" in params and params["mode"] is not None:
            mode = str(params["mode"]).strip().lower()
            if mode not in VALID_AC_MODES:
                raise DeviceControlError(f"AC mode must be one of: {', '.join(sorted(VALID_AC_MODES))}.")
            cleaned["mode"] = mode

        if "fan_speed" in params and params["fan_speed"] is not None:
            fs = str(params["fan_speed"]).strip().lower()
            if fs not in VALID_AC_FAN_SPEEDS:
                raise DeviceControlError(f"AC fan_speed must be one of: {', '.join(sorted(VALID_AC_FAN_SPEEDS))}.")
            cleaned["fan_speed"] = fs

    else:
        # SMART_PLUG and OTHER allow safe scalar JSON parameters
        for key, value in params.items():
            if key in {"is_on"}:
                continue
            if not isinstance(value, (str, int, float, bool)) and value is not None:
                raise DeviceControlError(f"Unsupported value type for parameter '{key}'.")
            cleaned[key] = value

    return cleaned


def _record_energy_session(device: Device, end_time, calculation_source: str = "SIMULATED_SESSION"):
    """
    Persist an EnergyRecord when an active device is turned off.
    Formula: kWh = Power (W) × Operating time (hours) ÷ 1,000
    """
    from history.models import EnergyRecord

    if not device.last_turned_on_at:
        return None

    elapsed_seconds = max(0.0, (end_time - device.last_turned_on_at).total_seconds())
    # Record even brief sessions (minimum 1 second) as precise simulated decimal hours
    if elapsed_seconds <= 0:
        return None

    duration_hours = (Decimal(str(elapsed_seconds)) / Decimal("3600")).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )
    if duration_hours <= Decimal("0.0000"):
        duration_hours = Decimal("0.0001")

    power_watts = Decimal(str(device.power_rating_watts))
    energy_kwh = (power_watts * duration_hours / Decimal("1000")).quantize(
        Decimal("0.000001"), rounding=ROUND_HALF_UP
    )

    owner = device.room.owner
    user_settings, _ = UserSettings.objects.get_or_create(
        user=owner,
        defaults={"dashboard_preferences": DEFAULT_DASHBOARD_PREFERENCES.copy()},
    )
    tariff = Decimal(str(user_settings.electricity_tariff_per_kwh))
    estimated_cost = (energy_kwh * tariff).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    return EnergyRecord.objects.create(
        owner=owner,
        device=device,
        device_name_snapshot=device.name,
        room=device.room,
        room_name_snapshot=device.room.name,
        period_start=device.last_turned_on_at,
        period_end=end_time,
        power_watts=power_watts,
        duration_hours=duration_hours,
        energy_kwh=energy_kwh,
        tariff_per_kwh=tariff,
        estimated_cost=estimated_cost,
        calculation_source=calculation_source,
    )


def apply_device_control(
    device: Device,
    actor,
    payload: dict,
    source: str = "WEB_MANUAL",
    action_label: str | None = None,
    energy_source: str = "SIMULATED_SESSION",
) -> dict:
    """
    Atomically validate and execute a simulated control action on a device.
    Returns dict with keys: device, previous_state, new_state, energy_record.
    Raises DeviceControlError if device is OFFLINE or payload is invalid.
    """
    from history.models import DeviceLog

    owner = device.room.owner
    now = timezone.now()

    offline_error_msg = None
    with transaction.atomic():
        locked_device = Device.objects.select_for_update().select_related("room", "room__owner", "category").get(pk=device.pk)

        prev_snapshot = {
            "is_on": locked_device.is_on,
            "connection_status": locked_device.connection_status,
            **(locked_device.current_state or {}),
        }

        # Simulated Offline Check — NEVER falsely update state when offline.
        # Record FAILED audit log and warning notification inside the committed
        # transaction, then raise DeviceControlError outside the atomic block
        # so the failure record is NOT rolled back.
        if locked_device.connection_status == Device.ConnectionStatus.OFFLINE:
            offline_error_msg = f"Device '{locked_device.name}' is currently simulated offline and cannot accept commands."
            DeviceLog.objects.create(
                owner=owner,
                device=locked_device,
                device_name_snapshot=locked_device.name,
                room_name_snapshot=locked_device.room.name,
                actor=actor,
                source=source,
                action=action_label or "CONTROL_REJECTED_OFFLINE",
                previous_state=prev_snapshot,
                new_state=prev_snapshot,
                status=DeviceLog.Status.FAILED,
                error_detail=offline_error_msg,
            )
            user_settings = UserSettings.objects.filter(user=owner).first()
            if not user_settings or user_settings.notify_offline_alerts:
                Notification.objects.create(
                    user=owner,
                    title="Offline Device Command Rejected",
                    message=offline_error_msg,
                    level=Notification.Level.WARNING,
                    category=Notification.Category.DEVICE_OFFLINE,
                )
        else:
            # Determine target power state
            target_is_on = locked_device.is_on
            if "is_on" in payload and payload["is_on"] is not None:
                if not isinstance(payload["is_on"], bool):
                    raise DeviceControlError("'is_on' must be a boolean value.")
                target_is_on = payload["is_on"]
            elif payload.get("toggle") is True:
                target_is_on = not locked_device.is_on

            # Validate type-specific state parameters
            state_inputs = payload.get("state") if isinstance(payload.get("state"), dict) else {}
            merged_inputs = {k: v for k, v in payload.items() if k not in {"is_on", "toggle", "state"}}
            merged_inputs.update(state_inputs)
            validated_params = validate_device_parameters(locked_device.device_type, merged_inputs)

            # Merge into current_state (keeping defaults intact)
            new_state_dict = {**get_default_state(locked_device.device_type), **(locked_device.current_state or {})}
            new_state_dict.update(validated_params)

            was_on = locked_device.is_on
            energy_record = None
            if was_on and not target_is_on:
                energy_record = _record_energy_session(locked_device, now, calculation_source=energy_source)
                locked_device.last_turned_on_at = None
            elif not was_on and target_is_on:
                locked_device.last_turned_on_at = now

            locked_device.is_on = target_is_on
            locked_device.current_state = new_state_dict
            locked_device.save(update_fields=["is_on", "current_state", "last_turned_on_at", "last_updated_at"])

            new_snapshot = {
                "is_on": locked_device.is_on,
                "connection_status": locked_device.connection_status,
                **(locked_device.current_state or {}),
            }

            if not action_label:
                if was_on != target_is_on and not validated_params:
                    action_label = "TURN_ON" if target_is_on else "TURN_OFF"
                else:
                    action_label = "SET_STATE"

            DeviceLog.objects.create(
                owner=owner,
                device=locked_device,
                device_name_snapshot=locked_device.name,
                room_name_snapshot=locked_device.room.name,
                actor=actor,
                source=source,
                action=action_label,
                previous_state=prev_snapshot,
                new_state=new_snapshot,
                status=DeviceLog.Status.SUCCESS,
            )

            return {
                "device": locked_device,
                "previous_state": prev_snapshot,
                "new_state": new_snapshot,
                "energy_record": energy_record,
            }

    raise DeviceControlError(offline_error_msg, status.HTTP_409_CONFLICT, code="device_offline")
