"""
Idempotent demo data seeder for SmartHome.
Usage: python manage.py seed_demo_data
"""
import random
from datetime import time, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from devices.models import Device, DeviceCategory, Room
from devices.services import ensure_default_device_settings
from history.models import DeviceLog, EnergyRecord
from schedules.models import RoutineAction, Schedule, ScheduleExecution, SmartRoutine
from schedules.services import compute_next_execution
from users.models import DEFAULT_DASHBOARD_PREFERENCES, Notification, User, UserSettings


class Command(BaseCommand):
    help = "Idempotently seed demo users, rooms, devices, schedules, routines, logs, and 30 days of energy estimates."

    @transaction.atomic
    def handle(self, *args, **options):
        now = timezone.now()
        today = now.date()

        # 1. Users
        admin_user, created = User.objects.get_or_create(
            username="admin",
            defaults={
                "email": "admin@smarthome.com",
                "first_name": "System",
                "last_name": "Administrator",
                "role": User.Role.ADMIN,
                "is_staff": True,
                "is_superuser": True,
                "phone_number": "+1-555-0100",
            },
        )
        if created:
            admin_user.set_password("Admin@12345")
            admin_user.save()
        UserSettings.objects.get_or_create(
            user=admin_user, defaults={"dashboard_preferences": DEFAULT_DASHBOARD_PREFERENCES.copy()}
        )

        demo_user, created = User.objects.get_or_create(
            username="demo_user",
            defaults={
                "email": "user@smarthome.com",
                "first_name": "Alex",
                "last_name": "Rahman",
                "role": User.Role.USER,
                "phone_number": "+1-555-0142",
            },
        )
        if created:
            demo_user.set_password("User@12345")
            demo_user.save()
        demo_settings, _ = UserSettings.objects.get_or_create(
            user=demo_user,
            defaults={
                "theme": UserSettings.Theme.DARK,
                "timezone": "UTC",
                "temperature_unit": UserSettings.TemperatureUnit.CELSIUS,
                "currency_symbol": "$",
                "electricity_tariff_per_kwh": Decimal("0.1500"),
                "dashboard_preferences": DEFAULT_DASHBOARD_PREFERENCES.copy(),
            },
        )

        alice_user, created = User.objects.get_or_create(
            username="alice",
            defaults={
                "email": "alice@smarthome.com",
                "first_name": "Alice",
                "last_name": "Johnson",
                "role": User.Role.USER,
                "phone_number": "+1-555-0199",
            },
        )
        if created:
            alice_user.set_password("Alice@12345")
            alice_user.save()
        UserSettings.objects.get_or_create(
            user=alice_user, defaults={"dashboard_preferences": DEFAULT_DASHBOARD_PREFERENCES.copy()}
        )

        # 2. Device Categories (6)
        categories_spec = [
            ("Smart Lighting", "smart-lighting", "Lightbulb", "Dimmable LED bulbs, strips, and ambient lamps", "12.00", "LIGHT"),
            ("Ceiling & Tower Fans", "ceiling-tower-fans", "Fan", "Variable-speed smart fans with oscillation", "55.00", "FAN"),
            ("Climate Control AC", "climate-control-ac", "AirVent", "Split and inverter air conditioners", "1450.00", "AC"),
            ("Smart Plugs", "smart-plugs", "Plug", "Connected power outlets and appliance switches", "180.00", "SMART_PLUG"),
            ("Security Sensors", "security-sensors", "ShieldCheck", "Motion, door, and perimeter status nodes", "8.00", "OTHER"),
            ("Appliances", "appliances", "Cpu", "Smart home appliances and utility devices", "250.00", "OTHER"),
        ]
        categories = {}
        for name, slug, icon, desc, watts, stype in categories_spec:
            cat, _ = DeviceCategory.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "icon": icon,
                    "description": desc,
                    "default_power_watts": Decimal(watts),
                    "supported_device_type": stype,
                    "is_active": True,
                },
            )
            categories[slug] = cat

        # 3. Rooms for demo_user (5)
        rooms_spec = [
            ("Living Room", "Primary family lounge and entertainment space", "LIVING_ROOM", "Sofa", "Ground Floor"),
            ("Master Bedroom", "Quiet sleeping suite with climate automation", "BEDROOM", "Bed", "First Floor"),
            ("Kitchen", "Cooking and dining utility zone", "KITCHEN", "Utensils", "Ground Floor"),
            ("Home Office", "Workstation desk lighting and power control", "OFFICE", "Laptop", "First Floor"),
            ("Garage", "Parking area and exterior lighting control", "GARAGE", "Car", "Ground Floor"),
        ]
        rooms = {}
        for name, desc, rtype, icon, floor in rooms_spec:
            room, _ = Room.objects.get_or_create(
                owner=demo_user,
                name=name,
                defaults={"description": desc, "room_type": rtype, "icon": icon, "floor": floor},
            )
            rooms[name] = room

        # Private room & device for Alice (demonstrates strict data isolation)
        alice_room, _ = Room.objects.get_or_create(
            owner=alice_user,
            name="Alice Studio",
            defaults={"description": "Private studio room", "room_type": "OFFICE", "icon": "Laptop", "floor": "Second Floor"},
        )
        alice_dev, _ = Device.objects.get_or_create(
            room=alice_room,
            name="Alice Desk Lamp",
            defaults={
                "category": categories["smart-lighting"],
                "device_type": "LIGHT",
                "is_on": True,
                "connection_status": "ONLINE",
                "power_rating_watts": Decimal("10.00"),
                "current_state": {"brightness": 75, "color_temp": 3800, "color": "#FFF6E5"},
                "last_turned_on_at": now - timedelta(hours=2),
            },
        )
        ensure_default_device_settings(alice_dev)

        # 4. Devices for demo_user (10 realistic devices, 1 intentionally OFFLINE)
        devices_spec = [
            ("Living Room", "smart-lighting", "Living Ceiling Light", "LIGHT", True, "ONLINE", "18.00", {"brightness": 85, "color_temp": 4000, "color": "#FFFFFF"}, True),
            ("Living Room", "climate-control-ac", "Living Room AC", "AC", True, "ONLINE", "1500.00", {"temperature": 22, "mode": "cool", "fan_speed": "auto"}, True),
            ("Living Room", "ceiling-tower-fans", "Lounge Ceiling Fan", "FAN", False, "ONLINE", "60.00", {"speed": 3, "oscillation": True}, False),
            ("Master Bedroom", "smart-lighting", "Bedside Warm Lamp", "LIGHT", True, "ONLINE", "9.00", {"brightness": 40, "color_temp": 2700, "color": "#FFD8A8"}, True),
            ("Master Bedroom", "climate-control-ac", "Bedroom Inverter AC", "AC", False, "ONLINE", "1200.00", {"temperature": 24, "mode": "cool", "fan_speed": "low"}, True),
            ("Master Bedroom", "ceiling-tower-fans", "Bedroom Tower Fan", "FAN", False, "ONLINE", "45.00", {"speed": 2, "oscillation": False}, False),
            ("Kitchen", "smart-lighting", "Kitchen Track Light", "LIGHT", False, "ONLINE", "24.00", {"brightness": 100, "color_temp": 5000, "color": "#FFFFFF"}, False),
            ("Kitchen", "smart-plugs", "Coffee Maker Plug", "SMART_PLUG", False, "ONLINE", "900.00", {}, False),
            ("Home Office", "smart-plugs", "Workstation Power Strip", "SMART_PLUG", True, "ONLINE", "210.00", {}, True),
            ("Garage", "security-sensors", "Garage Entry Sensor", "OTHER", False, "OFFLINE", "6.00", {}, False),
        ]
        devices = {}
        for rname, cslug, dname, dtype, is_on, conn, watts, state, fav in devices_spec:
            dev, _ = Device.objects.get_or_create(
                room=rooms[rname],
                name=dname,
                defaults={
                    "category": categories[cslug],
                    "device_type": dtype,
                    "is_on": is_on,
                    "connection_status": conn,
                    "power_rating_watts": Decimal(watts),
                    "current_state": state,
                    "is_favorite": fav,
                    "last_turned_on_at": (now - timedelta(hours=random.randint(1, 3))) if is_on else None,
                },
            )
            ensure_default_device_settings(dev)
            devices[dname] = dev

        # 5. Schedules (4)
        schedules_spec = [
            ("Morning Ceiling Light On", "Living Ceiling Light", "TURN_ON", {"brightness": 90, "color_temp": 4500}, "DAILY", [], time(7, 0), True),
            ("Evening AC Cool Mode", "Living Room AC", "SET_STATE", {"is_on": True, "temperature": 22, "mode": "cool", "fan_speed": "medium"}, "DAILY", [], time(19, 30), True),
            ("Weekday Office Shutdown", "Workstation Power Strip", "TURN_OFF", {}, "WEEKDAYS", [], time(18, 0), True),
            ("Weekend Garage Check", "Garage Entry Sensor", "TURN_ON", {}, "WEEKENDS", [], time(22, 0), False),
        ]
        seeded_schedules = []
        for sname, dname, action, params, rec, days, stime, enabled in schedules_spec:
            sched, _ = Schedule.objects.get_or_create(
                owner=demo_user,
                name=sname,
                defaults={
                    "device": devices[dname],
                    "action": action,
                    "action_parameters": params,
                    "timezone": "UTC",
                    "recurrence_type": rec,
                    "days_of_week": days,
                    "scheduled_time": stime,
                    "start_date": today - timedelta(days=7),
                    "is_enabled": enabled,
                },
            )
            sched.next_execution_at = compute_next_execution(sched)
            sched.save(update_fields=["next_execution_at"])
            seeded_schedules.append(sched)

        # 6. Smart Routines (2)
        morning_routine, mr_created = SmartRoutine.objects.get_or_create(
            owner=demo_user,
            name="Good Morning",
            defaults={"description": "Brighten living room, turn off bedroom lamp, and power up office desk.", "icon": "Sunrise", "is_active": True},
        )
        if mr_created:
            RoutineAction.objects.create(routine=morning_routine, device=devices["Living Ceiling Light"], order=0, action="SET_STATE", action_parameters={"is_on": True, "brightness": 90, "color_temp": 5000})
            RoutineAction.objects.create(routine=morning_routine, device=devices["Bedside Warm Lamp"], order=1, action="TURN_OFF", action_parameters={})
            RoutineAction.objects.create(routine=morning_routine, device=devices["Workstation Power Strip"], order=2, action="TURN_ON", action_parameters={})

        night_routine, nr_created = SmartRoutine.objects.get_or_create(
            owner=demo_user,
            name="Night Lockdown",
            defaults={"description": "Turn off main lights & office power, set bedroom lamp warm & dim.", "icon": "Moon", "is_active": True},
        )
        if nr_created:
            RoutineAction.objects.create(routine=night_routine, device=devices["Living Ceiling Light"], order=0, action="TURN_OFF", action_parameters={})
            RoutineAction.objects.create(routine=night_routine, device=devices["Kitchen Track Light"], order=1, action="TURN_OFF", action_parameters={})
            RoutineAction.objects.create(routine=night_routine, device=devices["Workstation Power Strip"], order=2, action="TURN_OFF", action_parameters={})
            RoutineAction.objects.create(routine=night_routine, device=devices["Bedside Warm Lamp"], order=3, action="SET_STATE", action_parameters={"is_on": True, "brightness": 25, "color_temp": 2500})

        # 7. Historical 30-day EnergyRecord entries (only seed if empty for demo_user)
        if not EnergyRecord.objects.filter(owner=demo_user).exists():
            rng = random.Random(2026)
            tariff = demo_settings.electricity_tariff_per_kwh
            energy_devices = [
                (devices["Living Room AC"], 2.0, 5.5),
                (devices["Bedroom Inverter AC"], 1.5, 4.0),
                (devices["Workstation Power Strip"], 4.0, 8.5),
                (devices["Coffee Maker Plug"], 0.3, 0.8),
                (devices["Living Ceiling Light"], 3.0, 6.5),
                (devices["Lounge Ceiling Fan"], 2.0, 5.0),
                (devices["Kitchen Track Light"], 1.5, 3.5),
                (devices["Bedside Warm Lamp"], 1.0, 3.0),
            ]
            bulk_records = []
            for days_ago in range(29, -1, -1):
                day_end = (now - timedelta(days=days_ago)).replace(hour=21, minute=0, second=0, microsecond=0)
                if day_end > now:
                    day_end = now - timedelta(minutes=15)
                for dev, min_h, max_h in energy_devices:
                    hrs = Decimal(str(round(rng.uniform(min_h, max_h), 2)))
                    watts = dev.power_rating_watts
                    kwh = (watts * hrs / Decimal("1000")).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
                    cost = (kwh * tariff).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
                    start_dt = day_end - timedelta(hours=float(hrs))
                    bulk_records.append(
                        EnergyRecord(
                            owner=demo_user,
                            device=dev,
                            device_name_snapshot=dev.name,
                            room=dev.room,
                            room_name_snapshot=dev.room.name,
                            period_start=start_dt,
                            period_end=day_end,
                            power_watts=watts,
                            duration_hours=hrs,
                            energy_kwh=kwh,
                            tariff_per_kwh=tariff,
                            estimated_cost=cost,
                            calculation_source=EnergyRecord.CalculationSource.DAILY_ROLLUP,
                        )
                    )
            EnergyRecord.objects.bulk_create(bulk_records)

        # 8. Seed 25+ DeviceLog entries and ScheduleExecution records if empty
        if DeviceLog.objects.filter(owner=demo_user).count() < 5:
            sample_events = [
                (devices["Living Ceiling Light"], "WEB_MANUAL", "TURN_ON", "SUCCESS", {"is_on": False, "brightness": 80}, {"is_on": True, "brightness": 85}, ""),
                (devices["Living Room AC"], "SCHEDULE", "SCHEDULE_SET_STATE", "SUCCESS", {"is_on": False, "temperature": 25}, {"is_on": True, "temperature": 22, "mode": "cool"}, ""),
                (devices["Garage Entry Sensor"], "WEB_MANUAL", "CONTROL_REJECTED_OFFLINE", "FAILED", {"is_on": False, "connection_status": "OFFLINE"}, {"is_on": False, "connection_status": "OFFLINE"}, "Device 'Garage Entry Sensor' is currently simulated offline and cannot accept commands."),
                (devices["Workstation Power Strip"], "ROUTINE", "ROUTINE_TURN_ON", "SUCCESS", {"is_on": False}, {"is_on": True}, ""),
                (devices["Bedside Warm Lamp"], "WEB_MANUAL", "SET_STATE", "SUCCESS", {"is_on": True, "brightness": 70}, {"is_on": True, "brightness": 40}, ""),
                (devices["Lounge Ceiling Fan"], "WEB_MANUAL", "SET_STATE", "SUCCESS", {"is_on": True, "speed": 2}, {"is_on": True, "speed": 3}, ""),
                (devices["Coffee Maker Plug"], "SCHEDULE", "SCHEDULE_TURN_OFF", "SUCCESS", {"is_on": True}, {"is_on": False}, ""),
                (devices["Kitchen Track Light"], "BULK_CONTROL", "BULK_TURN_OFF", "SUCCESS", {"is_on": True}, {"is_on": False}, ""),
                (devices["Bedroom Inverter AC"], "WEB_MANUAL", "SET_STATE", "SUCCESS", {"is_on": False, "temperature": 22}, {"is_on": False, "temperature": 24}, ""),
                (devices["Garage Entry Sensor"], "SIMULATION", "SIMULATE_OFFLINE", "SUCCESS", {"connection_status": "ONLINE"}, {"connection_status": "OFFLINE"}, ""),
            ]
            for idx in range(28):
                dev, src, act, st, prev_s, new_s, err = sample_events[idx % len(sample_events)]
                log = DeviceLog.objects.create(
                    owner=demo_user,
                    device=dev,
                    device_name_snapshot=dev.name,
                    room_name_snapshot=dev.room.name,
                    actor=demo_user,
                    source=src,
                    action=act,
                    previous_state=prev_s,
                    new_state=new_s,
                    status=st,
                    error_detail=err,
                )
                DeviceLog.objects.filter(pk=log.pk).update(created_at=now - timedelta(hours=idx * 3 + 1))

        if not ScheduleExecution.objects.filter(schedule__owner=demo_user).exists() and seeded_schedules:
            for i in range(6):
                sched = seeded_schedules[i % len(seeded_schedules)]
                key = f"seed:sched:{sched.id}:{today - timedelta(days=i)}"
                st = ScheduleExecution.Status.SKIPPED if not sched.is_enabled else ScheduleExecution.Status.SUCCESS
                detail = (
                    "Skipped because schedule is disabled."
                    if st == ScheduleExecution.Status.SKIPPED
                    else f"Executed {sched.action} on '{sched.device.name}' successfully."
                )
                ex, _ = ScheduleExecution.objects.get_or_create(
                    execution_key=key,
                    defaults={
                        "schedule": sched,
                        "triggered_by": ScheduleExecution.TriggeredBy.SCHEDULER,
                        "completed_at": now - timedelta(days=i),
                        "status": st,
                        "result_details": detail,
                    },
                )
                ScheduleExecution.objects.filter(pk=ex.pk).update(started_at=now - timedelta(days=i, minutes=1))

        # 9. Sample Notifications
        if not Notification.objects.filter(user=demo_user).exists():
            Notification.objects.create(
                user=demo_user,
                title="Garage Entry Sensor is Offline",
                message="Simulated connection dropped in Garage. Control commands will be rejected until reconnected.",
                level=Notification.Level.WARNING,
                category=Notification.Category.DEVICE_OFFLINE,
                is_read=False,
            )
            Notification.objects.create(
                user=demo_user,
                title="Schedule 'Morning Ceiling Light On' Succeeded",
                message="Executed TURN_ON on 'Living Ceiling Light' successfully.",
                level=Notification.Level.SUCCESS,
                category=Notification.Category.SCHEDULE,
                is_read=False,
            )
            Notification.objects.create(
                user=demo_user,
                title="Welcome to SmartHome",
                message="Your simulated smart home environment is ready with 5 rooms and 10 devices.",
                level=Notification.Level.INFO,
                category=Notification.Category.SYSTEM,
                is_read=True,
            )

        self.stdout.write(self.style.SUCCESS("SmartHome demo data seeded successfully!"))
        self.stdout.write("  Admin : admin / admin@smarthome.com / Admin@12345")
        self.stdout.write("  User  : demo_user / user@smarthome.com / User@12345")
        self.stdout.write("  User2 : alice / alice@smarthome.com / Alice@12345")
