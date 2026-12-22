# Presentation Outline & Defense Guide — Deliverable D-4
## SmartHome — Intelligent Home Automation and Device Management System

## 1. 12-Slide Deck Structure
1. **Title Slide:** SmartHome — Intelligent Home Automation & Device Management System, team members, course info.
2. **Problem Statement & Objectives:** Fragmented smart device control, need for secure RBAC, offline resilience, scheduling, and transparent simulated energy analytics.
3. **System Scope & Simulation Transparency:** Clearly distinguishes software-simulated IoT state & energy estimation from physical hardware telemetry.
4. **3-Tier Architecture:** React 18 SPA ↔ Django 5.2 DRF REST API ↔ SQLite (local) / Supabase PostgreSQL (cloud).
5. **3NF Database Design:** ER Diagram of all 12+ normalized tables, snapshot preservation, and deletion policies.
6. **Authentication & RBAC Security:** PBKDF2 password hashing, SimpleJWT + token blacklist logout, `IsOwner` / `IsAdminRole` server-side enforcement.
7. **Simulated Device Control & Offline Handling:** Strict validation bounds (`LIGHT`, `FAN`, `AC`), `409 Conflict` offline rejection + persisted audit log.
8. **Idempotent Scheduling & Smart Routines:** `execution_key` uniqueness, timezone-aware recurrence, `run_schedules` worker & Vercel Cron endpoint.
9. **Simulated Energy Analytics:** `kWh = Power (W) × Hours ÷ 1,000`, live active sessions, Recharts dashboards, CSV exports.
10. **UI Showcase:** Dark/Light design system, Dashboard, Devices, Automation, Energy, History, Settings, Admin Console.
11. **Automated Testing & Bug Fixes:** 32/32 passing tests (`TC01`–`TC20` + 12 unit tests) and real rollback bug (`BUG-02`) caught and resolved.
12. **Future Enhancements & Q&A:** MQTT/ESP32 physical IoT bridge, Kotlin Android voice integration, Vercel + Supabase live deployment.

## 2. 10-Minute Live Demo Script
1. **Login (1 min):** Open `/login`, demonstrate one-click **Fill Demo User**, sign in.
2. **Dashboard (1.5 min):** Show KPI cards, Home Health alert banner (`Garage Entry Sensor` offline), run **Good Morning** smart routine, customize dashboard widget visibility.
3. **Rooms & Safe Delete (1.5 min):** Create a new room, show room detail page, attempt deleting a non-empty room to show the `409` reassign/cascade safety modal.
4. **Devices & Offline Handling (2 min):** Adjust Light brightness/color temp, Fan speed (`1-5`), AC temp (`16-30°C`), click **Set Offline** -> attempt turning on -> show warning banner + rejected command logged without changing state.
5. **Automation & Energy (2 min):** Create a schedule, click **Run Now**, open `/energy` to show Area/Bar/Donut charts, expand formula disclosure, export CSV.
6. **History & Settings (0.5 min):** Expand JSON diff viewer on `/history`; toggle Light/Dark theme on `/settings`.
7. **Admin Console (1.5 min):** Sign out, sign in with **Fill Demo Admin**, inspect `/admin` Platform Overview, Users tab (block/activate), Device Categories, and Global Audit Logs.

## 3. Team Contribution Breakdown Template
- **Farzana (Backend & Database Lead):** 3NF schema, custom user/RBAC models, device simulation & offline handling, `TC01`–`TC20` tests.
- **Borsha (Frontend & UI/UX Lead):** Design tokens (dark/light), React Router shell, Dashboard, Rooms, Devices, Energy Recharts views.
- **Lovely (Automation, QA & Docs Lead):** Schedule execution engine, Smart Routines, CSV exports, SRS/Design/Test Reports, defense deck.

## 4. 10 Likely Instructor Defense Q&A
1. **Why separate Django REST from React instead of Django templates?** Strict API-first separation allows sharing one backend across both React Web and Kotlin Android clients.
2. **How do you prevent duplicate schedule runs?** `ScheduleExecution.execution_key` has a `UNIQUE` database constraint claimed inside `transaction.atomic()` before invoking device control.
3. **Why did offline logs originally disappear?** Raising `DeviceControlError` inside `transaction.atomic()` triggered rollback; fixed by raising outside the block after committing the `FAILED` log.
4. **Are energy values real hardware measurements?** No — clearly labeled simulated estimates using `kWh = Power (W) × Hours ÷ 1,000`.
5. **How do you prevent User A from controlling User B's device?** Server-side queryset scoping (`Room.objects.filter(owner=request.user)`) and `IsOwner` permission classes.
6. **What happens to activity logs if a device is deleted?** `history_device_log.device` uses `on_delete=SET_NULL`, preserving `device_name_snapshot` and full history.
7. **How does the room deletion policy work?** Non-empty rooms return `409 Conflict` by default unless `?mode=reassign&target_room_id=<id>` or `?mode=cascade` is explicitly provided.
8. **How are passwords stored?** Django's PBKDF2-SHA256 password hasher; never plaintext.
9. **How is logout enforced for JWT?** `djangorestframework-simplejwt` `token_blacklist` blacklists the refresh token on `/api/auth/logout/`.
10. **How easy is switching from SQLite to Supabase PostgreSQL?** Set `DATABASE_URL` in `.env` / Vercel; `dj-database-url` switches automatically with `ssl_require=True` and `conn_max_age=0`.
