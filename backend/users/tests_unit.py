"""
SmartHome Unit & Edge-Case Test Suite (12 tests).
Covers role/is_staff sync, offline rejection, energy math, constraints, snapshots, and routines.
"""
from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from devices.models import Device, DeviceCategory, Room
from devices.services import DeviceControlError, apply_device_control, validate_device_parameters
from history.models import DeviceLog, EnergyRecord
from schedules.models import RoutineAction, SmartRoutine
from schedules.services import execute_routine
from users.models import User, UserSettings


class SmartHomeUnitTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="unit_user", email="unit@smarthome.com", password="UnitPassword@123", role=User.Role.USER
        )
        UserSettings.objects.create(user=self.user, electricity_tariff_per_kwh=Decimal("0.2500"))
        self.admin = User.objects.create_user(
            username="unit_admin", email="unit_admin@smarthome.com", password="AdminPassword@123", role=User.Role.ADMIN
        )
        self.cat = DeviceCategory.objects.create(
            name="Unit Light", slug="unit-light", default_power_watts=Decimal("100.00"), supported_device_type="LIGHT"
        )
        self.room = Room.objects.create(owner=self.user, name="Lab Room", room_type=Room.RoomType.OFFICE)

    def test_01_admin_role_syncs_is_staff_true(self):
        self.assertTrue(self.admin.is_staff)
        self.assertEqual(self.admin.role, User.Role.ADMIN)

    def test_02_normal_user_role_syncs_is_staff_false(self):
        self.user.is_staff = True
        self.user.save()
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_staff)

    def test_03_superuser_forces_admin_role(self):
        su = User.objects.create_superuser(username="su_test", email="su@smarthome.com", password="SuperPassword@123")
        self.assertEqual(su.role, User.Role.ADMIN)
        self.assertTrue(su.is_staff)

    def test_04_room_unique_per_owner_constraint(self):
        with self.assertRaises(IntegrityError):
            Room.objects.create(owner=self.user, name="Lab Room", room_type=Room.RoomType.OTHER)

    def test_05_offline_device_control_rejected_and_logged(self):
        dev = Device.objects.create(
            room=self.room,
            category=self.cat,
            name="Offline Bulb",
            device_type=Device.DeviceType.LIGHT,
            connection_status=Device.ConnectionStatus.OFFLINE,
            is_on=False,
        )
        with self.assertRaises(DeviceControlError) as ctx:
            apply_device_control(dev, self.user, {"is_on": True})
        self.assertEqual(ctx.exception.http_status, status.HTTP_409_CONFLICT)
        dev.refresh_from_db()
        self.assertFalse(dev.is_on)
        self.assertTrue(DeviceLog.objects.filter(device=dev, status="FAILED").exists())

    def test_06_energy_session_recorded_on_turn_off(self):
        dev = Device.objects.create(
            room=self.room,
            category=self.cat,
            name="Heater Plug",
            device_type=Device.DeviceType.SMART_PLUG,
            power_rating_watts=Decimal("1000.00"),
            is_on=True,
            last_turned_on_at=timezone.now() - timedelta(hours=2),
        )
        result = apply_device_control(dev, self.user, {"is_on": False})
        rec = result["energy_record"]
        self.assertIsNotNone(rec)
        # 1000W * ~2h / 1000 = ~2.0 kWh; tariff = $0.25 -> ~$0.50
        self.assertAlmostEqual(float(rec.energy_kwh), 2.0, places=2)
        self.assertAlmostEqual(float(rec.estimated_cost), 0.50, places=2)

    def test_07_device_deletion_preserves_log_snapshot(self):
        dev = Device.objects.create(room=self.room, category=self.cat, name="Temp Lamp", device_type=Device.DeviceType.LIGHT)
        log = DeviceLog.objects.create(
            owner=self.user, device=dev, device_name_snapshot="Temp Lamp", room_name_snapshot="Lab Room", action="TURN_ON"
        )
        dev.delete()
        log.refresh_from_db()
        self.assertIsNone(log.device)
        self.assertEqual(log.device_name_snapshot, "Temp Lamp")

    def test_08_validate_light_brightness_bounds(self):
        self.assertEqual(validate_device_parameters("LIGHT", {"brightness": 100})["brightness"], 100)
        with self.assertRaises(DeviceControlError):
            validate_device_parameters("LIGHT", {"brightness": 101})

    def test_09_validate_light_hex_color(self):
        self.assertEqual(validate_device_parameters("LIGHT", {"color": "#aabbcc"})["color"], "#AABBCC")
        with self.assertRaises(DeviceControlError):
            validate_device_parameters("LIGHT", {"color": "not-a-color"})

    def test_10_smart_routine_executes_multiple_devices(self):
        d1 = Device.objects.create(room=self.room, category=self.cat, name="R1 Light", device_type="LIGHT", is_on=False)
        d2 = Device.objects.create(room=self.room, category=self.cat, name="R2 Light", device_type="LIGHT", is_on=True)
        routine = SmartRoutine.objects.create(owner=self.user, name="Movie Mode")
        RoutineAction.objects.create(routine=routine, device=d1, order=0, action="SET_STATE", action_parameters={"is_on": True, "brightness": 20})
        RoutineAction.objects.create(routine=routine, device=d2, order=1, action="TURN_OFF", action_parameters={})
        outcome = execute_routine(routine, self.user)
        self.assertEqual(outcome["summary"]["succeeded"], 2)
        d1.refresh_from_db()
        d2.refresh_from_db()
        self.assertTrue(d1.is_on)
        self.assertEqual(d1.current_state["brightness"], 20)
        self.assertFalse(d2.is_on)


class SmartHomeAuthEdgeTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="edge_admin", email="edge_admin@smarthome.com", password="AdminPassword@123", role=User.Role.ADMIN
        )
        self.user = User.objects.create_user(
            username="edge_user", email="edge_user@smarthome.com", password="UserPassword@123", role=User.Role.USER
        )

    def test_11_logout_blacklists_refresh_token(self):
        refresh = RefreshToken.for_user(self.user)
        self.client.force_authenticate(user=self.user)
        logout_resp = self.client.post("/api/auth/logout/", {"refresh": str(refresh)}, format="json")
        self.assertEqual(logout_resp.status_code, status.HTTP_200_OK)

        refresh_resp = self.client.post("/api/auth/token/refresh/", {"refresh": str(refresh)}, format="json")
        self.assertEqual(refresh_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_12_admin_cannot_self_deactivate(self):
        self.client.force_authenticate(user=self.admin)
        resp = self.client.patch(f"/api/admin/users/{self.admin.id}/", {"is_active": False}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
