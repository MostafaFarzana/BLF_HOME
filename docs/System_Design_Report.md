# System Design Report — Deliverable D-2
## SmartHome — Intelligent Home Automation and Device Management System

## 1. Three-Tier Logical Architecture

```mermaid
flowchart TB
    subgraph Presentation["Presentation Tier (Clients)"]
        WEB["React 18 + Vite SPA<br/>Tailwind CSS · Recharts · Axios"]
        AND["Kotlin Android Client<br/>(Shared REST API & Voice Commands)"]
    end

    subgraph Application["Application Tier (Django 5.2 + DRF)"]
        AUTH["Auth & RBAC Middleware<br/>SimpleJWT + Token Blacklist"]
        API["REST API Endpoints (/api/*)<br/>drf-spectacular OpenAPI 3"]
        SIM["Device Simulation Service<br/>devices/services.py"]
        SCH["Idempotent Schedule Engine<br/>schedules/services.py"]
        ENG["Energy & Analytics Engine<br/>history/views.py"]
    end

    subgraph Data["Data Tier (3NF Relational Storage)"]
        SQLITE["SQLite (Local Dev Default)"]
        SUPA["Supabase PostgreSQL (Production)<br/>SSL + Transaction Pooler"]
    end

    WEB -->|HTTPS JSON + Bearer JWT| AUTH
    AND -->|HTTPS JSON + Bearer JWT| AUTH
    AUTH --> API
    API --> SIM
    API --> SCH
    API --> ENG
    SCH --> SIM
    SIM --> SQLITE
    SIM --> SUPA
    ENG --> SQLITE
    ENG --> SUPA
```

## 2. Database ER Diagram (3NF — 12+ Normalized Tables)
See full DDL in [`database/schema.sql`](../database/schema.sql) and data dictionary in [`database/database_documentation.md`](../database/database_documentation.md).

Core entities:
1. `users_user` (Custom User with `email` unique, `role`, synced `is_staff`)
2. `users_user_settings` (1-to-1 theme, timezone, °C/°F, currency, tariff, widget prefs)
3. `users_notification` (Unread schedule, offline, and security alerts)
4. `devices_room` (Owner-scoped rooms with unique `(owner, name)`)
5. `devices_device_category` (Admin-managed reusable catalog)
6. `devices_device` (Simulated state, `connection_status`, `power_rating_watts`, `is_favorite`)
7. `devices_device_settings` (1-to-1 device parameter limits and flags)
8. `schedules_schedule` (Timezone-aware recurrence rules with `next_execution_at`)
9. `schedules_schedule_execution` (Idempotent audit log via unique `execution_key`)
10. `schedules_smart_routine` & `schedules_routine_action` (Multi-device scenes)
11. `history_device_log` (Immutable audit log with `SET_NULL` snapshot retention)
12. `history_energy_record` (Simulated `kWh = W * hrs / 1000` energy records)

## 3. REST API Endpoint Summary

| Domain | Method | Path | Auth / Role | Purpose |
|---|---|---|---|---|
| Auth | POST | `/api/auth/register/` | Public | Create account + `UserSettings` (`201`) |
| Auth | POST | `/api/auth/login/` | Public | Username/email login → JWT pair (`200`/`401`) |
| Auth | POST | `/api/auth/token/refresh/` | Public | Rotate refresh & issue access JWT |
| Auth | POST | `/api/auth/logout/` | Auth | Blacklist refresh token |
| Auth | GET/PATCH | `/api/auth/profile/` | Auth | Read/update current profile |
| Auth | POST | `/api/auth/change-password/` | Auth | Verify current & update password |
| Auth | POST | `/api/auth/forgot-password/` | Public | Simulated password reset request |
| Settings | GET/PATCH | `/api/settings/` | Auth | Read/update `UserSettings` |
| Notif | GET/POST | `/api/notifications/` | Auth | List, mark read, mark all read |
| Rooms | CRUD | `/api/rooms/` | Owner | Room CRUD + deletion policy (`409`/reassign/cascade) |
| Categories | GET | `/api/device-categories/` | Auth | List active categories |
| Devices | CRUD | `/api/devices/` | Owner | Device CRUD, filters, search, favorites |
| Devices | POST | `/api/devices/{id}/control/` | Owner | Simulated control + offline check (`409`) |
| Devices | POST | `/api/devices/{id}/simulate-connection/` | Owner | Toggle `ONLINE`/`OFFLINE` |
| Devices | POST | `/api/devices/bulk-control/` | Owner | Bulk Turn On/Off/Toggle |
| Devices | GET | `/api/devices/{id}/history/` | Owner | Paginated single-device log |
| Schedules | CRUD | `/api/schedules/` | Owner | Schedule CRUD, `toggle/`, `execute/`, `executions/` |
| Schedules | POST/GET | `/api/schedules/run-due/` | Admin / Cron Secret | Vercel Cron trigger for due schedules |
| Routines | CRUD | `/api/routines/` | Owner | Smart Routine CRUD & `execute/` |
| Dashboard | GET | `/api/dashboard/summary/` | Auth | Aggregated KPIs, alerts, favorites, rooms, feed |
| History | GET | `/api/history/` & `export-csv/` | Owner | Filtered audit trail + CSV |
| Energy | GET | `/api/energy/summary/`, `daily/`, `monthly/`, `export-csv/` | Owner | Simulated energy analytics + CSV |
| Admin | GET/PATCH | `/api/admin/users/` | ADMIN | Search & activate/deactivate/role |
| Admin | GET | `/api/admin/statistics/` | ADMIN | Platform KPIs, trends & DB health |
| Admin | GET | `/api/admin/activity/` | ADMIN | Global audit logs |
| Admin | CRUD | `/api/admin/categories/` | ADMIN | Category catalog management |
| Docs | GET | `/api/schema/` & `/api/docs/` | Public | OpenAPI 3 JSON & Swagger UI |

## 4. UI Architecture & Wireframe Overview
All 9 page groups share a restrained Dark Theme (`#101318` canvas, `#171B22` sidebar, `#1D232C` card, `#8BC7B1` primary accent, `#A7B7E8` secondary accent) plus a Light Theme toggle via RGB CSS variables in `frontend/src/styles/index.css`.

- **Shell:** Fixed 256px desktop sidebar (`>= 1024px`), collapsible drawer on mobile, sticky top bar with `Simulated IoT Environment` pill and `NotificationBell` popover.
- **Pages:** Auth (`/login`, `/register`, `/forgot-password`), Dashboard (`/dashboard`), Rooms (`/rooms`, `/rooms/:id`), Devices (`/devices`, `/devices/:id`), Automation (`/schedules`), Energy (`/energy`), Activity History (`/history`), Settings (`/settings`), Administration (`/admin`).

## 5. Key Engineering Decisions
1. **Offline Audit Persistence:** Raised `DeviceControlError(409)` *outside* `transaction.atomic()` so `FAILED` `DeviceLog` entries and warning `Notifications` commit permanently rather than rolling back.
2. **Idempotent Scheduling:** Claimed `execution_key` (`UNIQUE`) before invoking `devices/services.py` so retries/concurrent workers cannot double-toggle devices.
3. **RGB CSS Design Tokens:** Defined Tailwind colors using RGB channels (`rgb(var(--color-primary) / <alpha-value>)`) so opacity modifiers work seamlessly in both Dark and Light modes.
4. **Dual-Database Readiness:** Default SQLite zero-config locally; `dj-database-url` with `conn_max_age=0` and `ssl_require=True` for Supabase PostgreSQL serverless pooling.
