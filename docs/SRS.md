# Software Requirements Specification (SRS) — Deliverable D-1
## SmartHome — Intelligent Home Automation and Device Management System

**Version:** 1.0  
**Repository:** `BLF_HOME`  
**Status:** Production-Ready Simulated IoT Platform  

---

## 1. Project Overview & Scope

SmartHome is a full-stack web application that enables homeowners and administrators to organize rooms, control simulated smart home devices (Lights, Fans, Air Conditioners, Smart Plugs, and Sensors), execute time-based schedules and multi-device smart routines, monitor immutable activity logs, and analyze simulated energy consumption estimates.

### 1.1 Architecture Scope
- **Frontend:** React 18 SPA (Vite, React Router v6, Tailwind CSS, Lucide icons, Recharts, Axios).
- **Backend:** Django 5.2 + Django REST Framework (DRF) single authoritative REST API with JWT authentication (`djangorestframework-simplejwt` with token blacklisting) and OpenAPI 3 documentation (`drf-spectacular`).
- **Database:** SQLite for zero-config local development; Supabase PostgreSQL (`DATABASE_URL` with SSL and Transaction Pooler support) for production deployment.
- **Simulation Transparency:** Device hardware interactions and energy consumption are simulated in software and explicitly labeled in the UI and API responses (`"Simulated IoT Environment"`, `"Estimated Consumption (Simulated)"`).
- **Client Compatibility:** REST API supports both the React web client and Kotlin Android mobile/voice clients.

---

## 2. User Roles & RBAC Matrix

| Capability | Normal User (`USER`) | Administrator (`ADMIN`) |
|---|:---:|:---:|
| Register, login, refresh JWT, logout | Yes | Yes |
| Update own profile, password & preferences | Yes | Yes |
| CRUD own rooms & apply deletion policy | Yes | Yes |
| CRUD & control own simulated devices | Yes | Yes |
| Access another user's rooms/devices/logs | **Denied (`403`/`404`)** | Scoped via Admin Console only |
| Manage schedules & smart routines | Yes (own) | Yes (own) |
| View own activity history & export CSV | Yes | Yes |
| View own simulated energy analytics & CSV | Yes | Yes |
| List/search/activate/deactivate users | **Denied (`403`)** | Yes |
| Manage global `DeviceCategory` catalog | **Denied (`403`)** | Yes |
| View platform statistics & global audit logs | **Denied (`403`)** | Yes |

---

## 3. Functional Requirements (`FR-01` to `FR-30`)

| ID | Requirement | Priority |
|---|---|---|
| `FR-01` | The system shall allow new users to register with a unique username, unique email, and strong password (≥ 8 chars), returning JWT tokens and auto-creating `UserSettings`. | High |
| `FR-02` | The system shall reject registration attempts with duplicate email addresses or usernames with HTTP `400`. | High |
| `FR-03` | The system shall authenticate users via username or email and return `access` and `refresh` JWT tokens. | High |
| `FR-04` | The system shall reject invalid credentials with HTTP `401` without leaking whether the username exists. | High |
| `FR-05` | The system shall support JWT refresh rotation and blacklist refresh tokens upon logout. | High |
| `FR-06` | The system shall reject unauthenticated requests to all protected endpoints with HTTP `401`. | High |
| `FR-07` | The system shall allow users to update their own profile (`first_name`, `last_name`, `email`, `phone_number`) and change their password after verifying the current password. | High |
| `FR-08` | The system shall persist per-user settings: `theme` (`dark`/`light`), `timezone`, `temperature_unit` (`C`/`F`), `currency_symbol`, `electricity_tariff_per_kwh`, notification toggles, and dashboard widget preferences. | Medium |
| `FR-09` | The system shall allow users to create, view, update, and filter their own rooms by `room_type` and keyword search. | High |
| `FR-10` | The system shall enforce a documented room deletion policy: reject deletion of non-empty rooms with HTTP `409` unless `?mode=reassign&target_room_id=<id>` or `?mode=cascade` is explicitly supplied. | High |
| `FR-11` | The system shall enforce unique room names per owner (`UNIQUE(owner, name)`). | Medium |
| `FR-12` | The system shall allow users to add, edit, delete, search, filter, and favorite devices assigned to owned rooms and active categories. | High |
| `FR-13` | The system shall validate `LIGHT` controls: `brightness` ∈ `[0, 100]`, `color_temp` ∈ `[2000, 6500]`, `color` matching `#RRGGBB`. | High |
| `FR-14` | The system shall validate `FAN` controls: integer `speed` ∈ `[1, 5]`, boolean `oscillation`; out-of-range values return HTTP `400`. | High |
| `FR-15` | The system shall validate `AC` controls: numeric `temperature` ∈ `[16, 30]` °C, `mode` ∈ `{cool, heat, dry, fan, auto}`, `fan_speed` ∈ `{low, medium, high, auto}`; out-of-range values return HTTP `400`. | High |
| `FR-16` | The system shall allow toggling simulated `connection_status` (`ONLINE`/`OFFLINE`) independently from `is_on`. | High |
| `FR-17` | The system shall reject control commands targeting `OFFLINE` devices with HTTP `409`, record a persisted `FAILED` `DeviceLog`, create a warning `Notification`, and leave device state unchanged. | High |
| `FR-18` | The system shall support bulk device control (`TURN_ON`, `TURN_OFF`, `TOGGLE`) across multiple user-owned devices. | Medium |
| `FR-19` | The system shall enforce strict object-level ownership so users can never view or control another user's room, device, schedule, routine, or log. | High |
| `FR-20` | The system shall allow users to create, update, delete, enable/disable, and manually test time-based device schedules (`ONCE`, `DAILY`, `WEEKDAYS`, `WEEKENDS`, `WEEKLY`) with timezone-aware `next_execution_at`. | High |
| `FR-21` | The scheduling engine (`run_schedules` command and `/api/schedules/run-due/`) shall skip disabled or expired schedules and guarantee idempotent execution via unique `execution_key`. | High |
| `FR-22` | The system shall allow users to create and execute multi-device `SmartRoutine` presets (ordered `RoutineAction` steps). | Medium |
| `FR-23` | The system shall record an immutable `DeviceLog` entry for every manual, scheduled, routine, bulk, simulation, auth, and admin action, preserving `device_name_snapshot` even if the device is later deleted. | High |
| `FR-24` | The system shall provide paginated activity history filtering (`device`, `source`, `status`, `date_from`, `date_to`, `search`) and CSV export. | High |
| `FR-25` | The system shall record an `EnergyRecord` whenever an active device is turned off using `kWh = Power (W) × Operating time (hours) ÷ 1,000` and `cost = kWh × tariff_per_kwh`. | High |
| `FR-26` | The system shall provide daily, weekly, and monthly energy analytics with room, device, and category breakdowns, live active-session estimates, period comparison, insights, and CSV export. | High |
| `FR-27` | The system shall provide a `/api/dashboard/summary/` endpoint aggregating KPIs, Home Health alerts, favorite devices, smart routines, room summaries, upcoming schedules, and recent activity. | Medium |
| `FR-28` | The system shall provide a per-user Notification Center with unread counts, mark-as-read, and mark-all-read endpoints. | Medium |
| `FR-29` | Administrators shall be able to search users, activate/deactivate accounts (preventing self-deactivation), change roles, and manage global `DeviceCategory` records. | High |
| `FR-30` | Administrators shall be able to view platform-wide KPIs, 7-day activity trends, database health checks, and global audit logs. | Medium |

---

## 4. Non-Functional Requirements (`NFR-01` to `NFR-12`)

- `NFR-01` **Password Security:** All passwords shall be hashed using Django's PBKDF2-SHA256 hasher; plaintext passwords are never stored or returned.
- `NFR-02` **Route Protection:** All non-auth API endpoints require a valid JWT Bearer token; frontend protected routes redirect unauthenticated sessions to `/login`.
- `NFR-03` **Authorization Enforcement:** RBAC and object ownership are enforced server-side via DRF permission classes and queryset filtering (`filter(owner=request.user)`).
- `NFR-04` **Performance:** Standard API list queries shall use `select_related`/`prefetch_related` and database indexes; primary SPA pages target `< 2.0 s` interactive load time on local broadband.
- `NFR-05` **Responsiveness & Desktop Usability:** The UI shall provide an uncluttered sidebar layout at `1280px+` desktop widths and collapse cleanly into a drawer on mobile/tablet (`375px–1024px`).
- `NFR-06` **Error Hygiene:** Unhandled server exceptions return structured JSON `500` responses without exposing Python stack traces.
- `NFR-07` **Idempotency:** Duplicate schedule triggers sharing an `execution_key` shall execute the target device action exactly once.
- `NFR-08` **Atomicity:** Device control transitions and schedule execution claims execute inside `transaction.atomic()`. Offline rejections persist `FAILED` logs without rolling back.
- `NFR-09` **Data Integrity:** All foreign keys enforce explicit `on_delete` policies (`PROTECT`, `CASCADE`, or `SET_NULL`), plus `UniqueConstraint` and `CheckConstraint` rules.
- `NFR-10` **Portability:** Zero-config SQLite locally; seamless Supabase PostgreSQL switching via `DATABASE_URL` with SSL.
- `NFR-11` **API Discoverability:** OpenAPI 3 schema (`/api/schema/`) and interactive Swagger UI (`/api/docs/`) are auto-generated from serializers and views.
- `NFR-12` **Accessibility & Visual Consistency:** Consistent Lucide iconography, keyboard-dismissible modals (`Escape`), and WCAG-readable contrast across both Dark and Light themes.

---

## 5. Use Case Diagram & Narratives

```mermaid
flowchart LR
    U(["Normal User"])
    A(["Administrator"])

    subgraph SmartHome["SmartHome System Boundary"]
        UC1["Register / Authenticate (JWT)"]
        UC2["Manage Rooms (Safe Delete)"]
        UC3["Control Simulated Devices"]
        UC4["Toggle Simulated Online/Offline"]
        UC5["Manage Schedules & Routines"]
        UC6["View Activity History & Export CSV"]
        UC7["Analyze Simulated Energy & Cost"]
        UC8["Manage Profile, Theme & Notifications"]
        UC9["Manage Users & Block Accounts"]
        UC10["Manage Device Categories"]
        UC11["Monitor Platform Health & Audit Logs"]
    end

    U --> UC1
    U --> UC2
    U --> UC3
    U --> UC4
    U --> UC5
    U --> UC6
    U --> UC7
    U --> UC8

    A --> UC1
    A --> UC9
    A --> UC10
    A --> UC11

    UC3 -.->|"&lt;&lt;include&gt;&gt;"| UC6
    UC5 -.->|"&lt;&lt;include&gt;&gt;"| UC3
    UC3 -.->|"&lt;&lt;extend&gt;&gt;"| UC4
```

### Key Use Case Narrative: Control Simulated Device (`UC3`)
- **Primary Actor:** Normal User
- **Precondition:** User holds a valid JWT access token and owns the target device.
- **Main Flow:** User toggles power or updates type-specific parameters (`brightness`, `speed`, `temperature`, `mode`). Backend verifies ownership, checks `connection_status == ONLINE`, validates parameter bounds, persists state, records an `EnergyRecord` if turned off, writes a `SUCCESS` `DeviceLog`, and returns the updated device JSON.
- **Alternate Flow (Offline):** If `connection_status == OFFLINE`, backend commits a `FAILED` `DeviceLog` and warning `Notification`, leaves device state untouched, and returns HTTP `409 Conflict`.

---

## 6. Glossary
- **3NF:** Third Normal Form relational database normalization.
- **Idempotency Key (`execution_key`):** Unique identifier preventing duplicate execution of the same schedule slot.
- **RBAC:** Role-Based Access Control (`USER` vs `ADMIN`).
- **Simulated IoT Environment:** Software-modeled device state and energy estimates without physical sensor hardware.
