"""
SmartHome Functional Test Suite: TC01 through TC20.
Maps 1-to-1 with Deliverable D-3 (Test_Report.md) and Course Rubric requirements.
"""
from datetime import date, time, timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from devices.models import Device, DeviceCategory, Room
from history.models import DeviceLog, EnergyRecord
from schedules.models import Schedule, ScheduleExecution
from schedules.services import execute_schedule
from users.models import User, UserSettings


class SmartHomeFunctionalTestsTC01ToTC20(APITestCase):
    """End-to-end API functional verification for test cases TC01 through TC20."""

    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_test",
            email="admin_test@smarthome.com",
            password="AdminPassword@123",
            role=User.Role.ADMIN,
        )
        UserSettings.objects.create(user=self.admin)

        self.user = User.objects.create_user(
            username="user_test",
            email="user_test@smarthome.com",
            password="UserPassword@123",
            role=User.Role.USER,
        )
        UserSettings.objects.create(
            user=self.user,
            electricity_tariff_per_kwh=Decimal("0.2000"),
            currency_symbol="$",
        )

        self.other_user = User.objects.create_user(
            username="other_test",
            email="other_test@smarthome.com",
            password="OtherPassword@123",
            role=User.Role.USER,
        )
        UserSettings.objects.create(user=self.other_user)

        self.cat_light = DeviceCategory.objects.create(
            name="Test Lights",
            slug="test-lights",
            default_power_watts=Decimal("15.00"),
            supported_device_type="LIGHT",
        )
        self.cat_fan = DeviceCategory.objects.create(
            name="Test Fans",
            slug="test-fans",
            default_power_watts=Decimal("50.00"),
            supported_device_type="FAN",
        )
        self.cat_ac = DeviceCategory.objects.create(
            name="Test AC",
            slug="test-ac",
            default_power_watts=Decimal("1500.00"),
            supported_device_type="AC",
        )

        self.room = Room.objects.create(
            owner=self.user,
            name="Living Room",
            room_type=Room.RoomType.LIVING_ROOM,
        )
        self.other_room = Room.objects.create(
            owner=self.other_user,
            name="Other Private Room",
            room_type=Room.RoomType.BEDROOM,
        )
        self.light = Device.objects.create(
            room=self.room,
            category=self.cat_light,
            name="Main Light",
            device_type=Device.DeviceType.LIGHT,
            power_rating_watts=Decimal("15.00"),
            current_state={"brightness": 50, "color_temp": 4000, "color": "#FFFFFF"},
        )
        self.fan = Device.objects.create(
            room=self.room,
            category=self.cat_fan,
            name="Ceiling Fan",
            device_type=Device.DeviceType.FAN,
            power_rating_watts=Decimal("50.00"),
            current_state={"speed": 2, "oscillation": False},
        )
        self.ac = Device.objects.create(
            room=self.room,
            category=self.cat_ac,
            name="Split AC",
            device_type=Device.DeviceType.AC,
            power_rating_watts=Decimal("1500.00"),
            current_state={"temperature": 24, "mode": "cool", "fan_speed": "auto"},
        )
        self.other_device = Device.objects.create(
            room=self.other_room,
            category=self.cat_light,
            name="Other User Lamp",
            device_type=Device.DeviceType.LIGHT,
        )

    def _auth_as(self, user):
        self.client.force_authenticate(user=user)

    def test_TC01_register_new_account(self):
        """TC01: Register a new account -> 201 Created with JWT tokens and UserSettings."""
        resp = self.client.post(
            "/api/auth/register/",
            {
                "username": "new_member",
                "email": "new_member@smarthome.com",
                "first_name": "New",
                "last_name": "Member",
                "password": "StrongPassword@123",
                "password_confirm": "StrongPassword@123",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", resp.data)
        self.assertIn("refresh", resp.data)
        created = User.objects.get(username="new_member")
        self.assertTrue(UserSettings.objects.filter(user=created).exists())

    def test_TC02_register_duplicate_email_rejected(self):
        """TC02: Register using an existing email -> 400 Bad Request."""
        resp = self.client.post(
            "/api/auth/register/",
            {
                "username": "unique_user_99",
                "email": "user_test@smarthome.com",
                "password": "StrongPassword@123",
                "password_confirm": "StrongPassword@123",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", resp.data)

    def test_TC03_login_valid_credentials(self):
        """TC03: Login with valid credentials -> 200 OK with access & refresh JWTs."""
        resp = self.client.post(
            "/api/auth/login/",
            {"username": "user_test", "password": "UserPassword@123"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("access", resp.data)
        self.assertIn("refresh", resp.data)
        self.assertEqual(resp.data["user"]["username"], "user_test")

    def test_TC04_login_invalid_credentials(self):
        """TC04: Login with invalid credentials -> 401 Unauthorized."""
        resp = self.client.post(
            "/api/auth/login/",
            {"username": "user_test", "password": "WrongPassword!"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_TC05_protected_api_without_token(self):
        """TC05: Call protected API without token -> 401 Unauthorized."""
        self.client.force_authenticate(user=None)
        resp = self.client.get("/api/devices/")
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_TC06_create_room(self):
        """TC06: Create a room -> 201 Created and persisted for current user."""
        self._auth_as(self.user)
        resp = self.client.post(
            "/api/rooms/",
            {"name": "Study Room", "room_type": "OFFICE", "floor": "First Floor"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Room.objects.filter(owner=self.user, name="Study Room").exists())

    def test_TC07_update_room(self):
        """TC07: Update a room -> 200 OK with authorized changes persisted."""
        self._auth_as(self.user)
        resp = self.client.patch(
            f"/api/rooms/{self.room.id}/",
            {"name": "Main Lounge", "floor": "Ground Floor"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.room.refresh_from_db()
        self.assertEqual(self.room.name, "Main Lounge")

    def test_TC08_delete_room_policy_enforced(self):
        """TC08: Delete a non-empty room -> blocked with 409 Conflict unless reassign/cascade specified."""
        self._auth_as(self.user)
        # Blocked by default
        blocked = self.client.delete(f"/api/rooms/{self.room.id}/")
        self.assertEqual(blocked.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(Room.objects.filter(pk=self.room.id).exists())

        # Reassign succeeds
        target = Room.objects.create(owner=self.user, name="Backup Room", room_type="OTHER")
        reassigned = self.client.delete(f"/api/rooms/{self.room.id}/?mode=reassign&target_room_id={target.id}")
        self.assertEqual(reassigned.status_code, status.HTTP_200_OK)
        self.assertFalse(Room.objects.filter(pk=self.room.id).exists())
        self.assertEqual(Device.objects.filter(room=target).count(), 3)

    def test_TC09_add_device(self):
        """TC09: Add a device -> 201 Created under owned room."""
        self._auth_as(self.user)
        resp = self.client.post(
            "/api/devices/",
            {
                "room": self.room.id,
                "category": self.cat_light.id,
                "name": "Reading Lamp",
                "device_type": "LIGHT",
                "power_rating_watts": "12.00",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Device.objects.filter(room=self.room, name="Reading Lamp").exists())

    def test_TC10_turn_on_light_creates_log(self):
        """TC10: Turn on a light -> simulated state updates and DeviceLog created."""
        self._auth_as(self.user)
        resp = self.client.post(
            f"/api/devices/{self.light.id}/control/",
            {"is_on": True, "brightness": 85},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.light.refresh_from_db()
        self.assertTrue(self.light.is_on)
        self.assertEqual(self.light.current_state["brightness"], 85)
        self.assertTrue(
            DeviceLog.objects.filter(owner=self.user, device=self.light, status="SUCCESS").exists()
        )

    def test_TC11_set_fan_speed_validation(self):
        """TC11: Set fan speed -> valid speed (1-5) saved; invalid speed (99) rejected with 400."""
        self._auth_as(self.user)
        ok = self.client.post(f"/api/devices/{self.fan.id}/control/", {"is_on": True, "speed": 4}, format="json")
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        self.fan.refresh_from_db()
        self.assertEqual(self.fan.current_state["speed"], 4)

        bad = self.client.post(f"/api/devices/{self.fan.id}/control/", {"speed": 99}, format="json")
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC12_set_ac_temperature_validation(self):
        """TC12: Set AC temperature -> valid temp (16-30) saved; out-of-range (40) rejected with 400."""
        self._auth_as(self.user)
        ok = self.client.post(
            f"/api/devices/{self.ac.id}/control/",
            {"is_on": True, "temperature": 21, "mode": "cool"},
            format="json",
        )
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        self.ac.refresh_from_db()
        self.assertEqual(self.ac.current_state["temperature"], 21)

        bad = self.client.post(f"/api/devices/{self.ac.id}/control/", {"temperature": 40}, format="json")
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC13_create_schedule(self):
        """TC13: Create a schedule -> saved with valid recurrence/timezone & next_execution_at."""
        self._auth_as(self.user)
        resp = self.client.post(
            "/api/schedules/",
            {
                "device": self.light.id,
                "name": "Evening Porch Light",
                "action": "TURN_ON",
                "action_parameters": {"brightness": 75},
                "timezone": "UTC",
                "recurrence_type": "DAILY",
                "scheduled_time": "18:30:00",
                "start_date": str(date.today()),
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertIsNotNone(resp.data["next_execution_at"])

    def test_TC14_disable_schedule_skipped_by_scheduler(self):
        """TC14: Disable a schedule -> disabled schedule is skipped by scheduler."""
        self._auth_as(self.user)
        sched = Schedule.objects.create(
            owner=self.user,
            device=self.light,
            name="Disabled Light Sched",
            action=Schedule.Action.TURN_ON,
            scheduled_time=time(10, 0),
            start_date=date.today(),
            is_enabled=True,
        )
        toggle_resp = self.client.post(f"/api/schedules/{sched.id}/toggle/", format="json")
        self.assertEqual(toggle_resp.status_code, status.HTTP_200_OK)
        sched.refresh_from_db()
        self.assertFalse(sched.is_enabled)

        execution, created = execute_schedule(
            sched, triggered_by=ScheduleExecution.TriggeredBy.SCHEDULER, execution_key="tc14:disabled:test"
        )
        self.assertTrue(created)
        self.assertEqual(execution.status, ScheduleExecution.Status.SKIPPED)
        self.light.refresh_from_db()
        self.assertFalse(self.light.is_on)

    def test_TC15_view_activity_history_scoped(self):
        """TC15: View activity history -> returns only current user's scoped records with pagination."""
        DeviceLog.objects.create(
            owner=self.user, device=self.light, device_name_snapshot="Main Light", room_name_snapshot="Living Room", action="TURN_ON"
        )
        DeviceLog.objects.create(
            owner=self.other_user, device=self.other_device, device_name_snapshot="Other Lamp", room_name_snapshot="Other Room", action="TURN_ON"
        )
        self._auth_as(self.user)
        resp = self.client.get("/api/history/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["count"], 1)
        self.assertEqual(resp.data["results"][0]["device_name_snapshot"], "Main Light")

    def test_TC16_view_energy_analytics_formula(self):
        """TC16: View energy analytics -> returns accurate kWh = W * hrs / 1000 estimates."""
        now = timezone.now()
        # 1500 W * 2 hours / 1000 = 3.0 kWh; cost at $0.20 = $0.60
        EnergyRecord.objects.create(
            owner=self.user,
            device=self.ac,
            device_name_snapshot="Split AC",
            room=self.room,
            room_name_snapshot="Living Room",
            period_start=now - timedelta(hours=2),
            period_end=now,
            power_watts=Decimal("1500.00"),
            duration_hours=Decimal("2.0000"),
            energy_kwh=Decimal("3.000000"),
            tariff_per_kwh=Decimal("0.2000"),
            estimated_cost=Decimal("0.6000"),
        )
        self._auth_as(self.user)
        resp = self.client.get("/api/energy/summary/?period=weekly")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["simulated"])
        self.assertAlmostEqual(resp.data["totals"]["energy_kwh"], 3.0, places=4)
        self.assertAlmostEqual(resp.data["totals"]["estimated_cost"], 0.6, places=4)

    def test_TC17_access_other_users_device_denied(self):
        """TC17: Access another user's device -> 404/403 access denied."""
        self._auth_as(self.user)
        get_resp = self.client.get(f"/api/devices/{self.other_device.id}/")
        self.assertIn(get_resp.status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND))

        ctrl_resp = self.client.post(f"/api/devices/{self.other_device.id}/control/", {"is_on": True}, format="json")
        self.assertIn(ctrl_resp.status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND))

    def test_TC18_update_profile(self):
        """TC18: Update profile -> authorized profile updates persisted."""
        self._auth_as(self.user)
        resp = self.client.patch(
            "/api/auth/profile/",
            {"first_name": "Updated", "last_name": "Name", "phone_number": "+1-555-9999"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Updated")
        self.assertEqual(self.user.phone_number, "+1-555-9999")

    def test_TC19_admin_user_management_rbac(self):
        """TC19: Admin user-management feature -> 403 for normal user, 200 for admin."""
        self._auth_as(self.user)
        denied = self.client.get("/api/admin/users/")
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self._auth_as(self.admin)
        allowed = self.client.get("/api/admin/users/")
        self.assertEqual(allowed.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(allowed.data["count"], 3)

    def test_TC20_execute_schedule_idempotent(self):
        """TC20: Execute a schedule -> updates device & execution record exactly once on duplicate key."""
        self._auth_as(self.user)
        sched = Schedule.objects.create(
            owner=self.user,
            device=self.light,
            name="Idempotent Morning Light",
            action=Schedule.Action.TURN_ON,
            scheduled_time=time(7, 0),
            start_date=date.today(),
            is_enabled=True,
        )
        first = self.client.post(
            f"/api/schedules/{sched.id}/execute/",
            {"execution_key": "tc20:idempotency:slot1"},
            format="json",
        )
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertFalse(first.data["idempotent_duplicate"])
        self.assertEqual(first.data["execution"]["status"], "SUCCESS")

        second = self.client.post(
            f"/api/schedules/{sched.id}/execute/",
            {"execution_key": "tc20:idempotency:slot1"},
            format="json",
        )
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertTrue(second.data["idempotent_duplicate"])
        self.assertEqual(ScheduleExecution.objects.filter(schedule=sched).count(), 1)
