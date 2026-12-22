# SmartHome Database Documentation (3NF Schema)

## 1. Normalization & Design Principles
The SmartHome relational database is strictly normalized to **Third Normal Form (3NF)**:
- **1NF**: All columns hold atomic values (with validated `JSONB` used strictly for dynamic device state attributes and dashboard widget preferences).
- **2NF**: All tables use single-column surrogate primary keys (`BIGSERIAL id`). No partial dependencies exist.
- **3NF**: Reusable device category metadata (`devices_device_category`), per-user preferences (`users_user_settings`), and device hardware settings (`devices_device_settings`) are isolated into dedicated tables. Audit logs (`history_device_log`) and energy records (`history_energy_record`) intentionally snapshot `device_name_snapshot` and `room_name_snapshot` so historical records remain accurate even after a device or room is deleted.

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    users_user ||--|| users_user_settings : "has preferences"
    users_user ||--o{ users_notification : "receives"
    users_user ||--o{ devices_room : "owns"
    users_user ||--o{ schedules_schedule : "creates"
    users_user ||--o{ schedules_smart_routine : "defines"
    users_user ||--o{ history_device_log : "owns audit"
    users_user ||--o{ history_energy_record : "owns energy"

    devices_room ||--o{ devices_device : "contains"
    devices_device_category ||--o{ devices_device : "classifies"
    devices_device ||--|| devices_device_settings : "configures"
    devices_device ||--o{ schedules_schedule : "targeted by"
    devices_device ||--o{ schedules_routine_action : "controlled by"
    devices_device |o--o{ history_device_log : "referenced by"
    devices_device |o--o{ history_energy_record : "measured by"

    schedules_schedule ||--o{ schedules_schedule_execution : "logs runs"
    schedules_smart_routine ||--o{ schedules_routine_action : "comprises"
```

## 3. Deletion Policies

| Relationship | `on_delete` Policy | Rationale |
|---|---|---|
| `devices_device.room` | `PROTECT` (API enforces `409 Conflict` unless `?mode=reassign` or `?mode=cascade`) | Prevents accidental orphaned or mass-deleted devices when deleting a room. |
| `devices_device.category` | `PROTECT` | Prevents deleting a device category currently in use; admins disable categories instead. |
| `history_device_log.device` | `SET_NULL` | Deleting a device NEVER destroys historical audit logs; `device_name_snapshot` preserves readability. |
| `history_energy_record.device` / `room` | `SET_NULL` | Historical energy consumption totals remain accurate after device/room removal. |
| `schedules_schedule.device` | `CASCADE` | Schedules targeting a deleted device are automatically removed. |
| `schedules_schedule_execution.schedule` | `CASCADE` | Execution logs belong directly to their parent schedule. |
| `users_user_settings.user` | `CASCADE` | 1-to-1 preferences are deleted alongside the user account. |

## 4. Key Indexes & Constraints
- `uq_room_owner_name`: `UNIQUE (owner_id, name)` on `devices_room`.
- `uq_routine_owner_name`: `UNIQUE (owner_id, name)` on `schedules_smart_routine`.
- `execution_key`: `UNIQUE` on `schedules_schedule_execution` to guarantee idempotent schedule execution.
- `chk_device_power_nonneg`, `chk_category_default_power_nonneg`, `chk_user_settings_tariff_nonneg`: non-negative numeric checks.
- Composite indexes on `(owner_id, is_enabled)`, `(is_enabled, next_execution_at)`, `(owner_id, created_at DESC)`, and `(owner_id, period_start, period_end)`.

## 5. Dual Database Compatibility
- **Local Development**: SQLite (`backend/db.sqlite3`) when `DATABASE_URL` is unset.
- **Production Cloud**: Supabase PostgreSQL via `DATABASE_URL` parsed by `dj-database-url` with `ssl_require=True` and `conn_max_age=0` (Transaction Pooler port `6543` compatible).
