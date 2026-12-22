# Test Report — Deliverable D-3
## SmartHome — Intelligent Home Automation and Device Management System

## 1. Test Plan & Environment
- **Backend Runtime:** Python 3.12.16, Django 5.2.20, DRF 3.16.1, SimpleJWT 5.5.1
- **Test Database:** Isolated in-memory SQLite (`file:memorydb_default`)
- **Automated Test Command:** `python manage.py test users.tests_functional users.tests_unit --verbosity=2`
- **Frontend Build Verification:** Node v22.23.5, Vite 6.4.6 (`npm run build` — 2,076 modules, 0 errors)
- **Execution Result:** **32 / 32 automated tests PASSED** (20 functional + 12 unit/edge tests)

## 2. Functional Test Cases (`TC01` – `TC20`)

| ID | Test Scenario | Input / Action | Expected Result | Actual Result | Status |
|---|---|---|---|---|:---:|
| `TC01` | Register a new account | `POST /api/auth/register/` valid payload | `201 Created`, JWT tokens & `UserSettings` created | `201 Created` with tokens & settings | **PASS** |
| `TC02` | Register duplicate email | `POST /api/auth/register/` existing email | `400 Bad Request` rejected | `400 Bad Request` on `email` field | **PASS** |
| `TC03` | Login valid credentials | `POST /api/auth/login/` valid creds | `200 OK` with `access` & `refresh` JWT | `200 OK` with JWT pair & profile | **PASS** |
| `TC04` | Login invalid credentials | `POST /api/auth/login/` wrong password | `401 Unauthorized` safely | `401 Unauthorized` | **PASS** |
| `TC05` | Protected API without token | `GET /api/devices/` unauthenticated | `401 Unauthorized` | `401 Unauthorized` | **PASS** |
| `TC06` | Create a room | `POST /api/rooms/` valid room | `201 Created`, owner scoped | `201 Created`, persisted | **PASS** |
| `TC07` | Update a room | `PATCH /api/rooms/{id}/` new name | `200 OK`, updated persisted | `200 OK`, DB updated | **PASS** |
| `TC08` | Delete room policy | `DELETE /api/rooms/{id}/` non-empty, then `?mode=reassign` | Blocked `409`; reassign succeeds `200` | `409` blocked; `200` reassigned | **PASS** |
| `TC09` | Add a device | `POST /api/devices/` in owned room | `201 Created` under room | `201 Created`, default settings added | **PASS** |
| `TC10` | Turn on a light | `POST /api/devices/{id}/control/` `is_on=true, brightness=85` | State updated & `DeviceLog` created | `200 OK`, state & log verified | **PASS** |
| `TC11` | Set fan speed validation | Speed `4` then invalid `99` | `4` saved (`200`); `99` rejected (`400`) | `200` for 4; `400` for 99 | **PASS** |
| `TC12` | Set AC temp validation | Temp `21` then invalid `40` | `21` saved (`200`); `40` rejected (`400`) | `200` for 21; `400` for 40 | **PASS** |
| `TC13` | Create a schedule | `POST /api/schedules/` DAILY rule | `201 Created` with `next_execution_at` | `201 Created`, timestamp computed | **PASS** |
| `TC14` | Disable a schedule | `POST /api/schedules/{id}/toggle/` then run scheduler | Disabled schedule marked `SKIPPED` | `SKIPPED`, light unchanged | **PASS** |
| `TC15` | Activity history scoping | `GET /api/history/` with multi-user logs | Returns only caller's records, paginated | Count=1, caller's log only | **PASS** |
| `TC16` | Energy analytics formula | `1500W × 2h ÷ 1000` at `$0.20/kWh` | `3.0 kWh`, `$0.60`, `simulated=true` | Exact `3.0 kWh` & `$0.60` | **PASS** |
| `TC17` | Cross-user device access | User A requests User B's device ID | `403`/`404` access denied | `404` denied (read & control) | **PASS** |
| `TC18` | Update profile | `PATCH /api/auth/profile/` | `200 OK`, fields updated | `200 OK`, DB verified | **PASS** |
| `TC19` | Admin user management RBAC | `GET /api/admin/users/` as USER then ADMIN | `403` for USER; `200` for ADMIN | `403` then `200` | **PASS** |
| `TC20` | Schedule idempotency | `POST /api/schedules/{id}/execute/` twice with same key | Executed once; 2nd returns duplicate flag | 1 execution row, `idempotent_duplicate=true` | **PASS** |

## 3. Unit & Edge-Case Test Summary (12 / 12 PASSED)
1. `test_01_admin_role_syncs_is_staff_true` — PASS
2. `test_02_normal_user_role_syncs_is_staff_false` — PASS
3. `test_03_superuser_forces_admin_role` — PASS
4. `test_04_room_unique_per_owner_constraint` — PASS
5. `test_05_offline_device_control_rejected_and_logged` — PASS
6. `test_06_energy_session_recorded_on_turn_off` — PASS
7. `test_07_device_deletion_preserves_log_snapshot` — PASS
8. `test_08_validate_light_brightness_bounds` — PASS
9. `test_09_validate_light_hex_color` — PASS
10. `test_10_smart_routine_executes_multiple_devices` — PASS
11. `test_11_logout_blacklists_refresh_token` — PASS
12. `test_12_admin_cannot_self_deactivate` — PASS

## 4. Bug Report Log (Discovered & Fixed During Development)

| Bug ID | Severity | Component | Description | Fix Applied | Status |
|---|---|---|---|---|:---:|
| `BUG-01` | Medium | `backend/devices/views.py` | `RoomSerializer` was referenced in `RoomViewSet` without being imported, causing a `NameError` during URL checks. | Added `RoomSerializer` to imports from `.serializers`. | **FIXED** |
| `BUG-02` | High | `backend/devices/services.py` | Raising `DeviceControlError` inside `transaction.atomic()` when a device was `OFFLINE` rolled back the `FAILED` `DeviceLog` and warning `Notification`. Caught by `test_05_offline_device_control_rejected_and_logged`. | Stored error message, committed the audit log & notification inside the atomic block, and raised `DeviceControlError(409)` outside the block. | **FIXED** |
| `BUG-03` | Medium | `frontend/src/styles/index.css` | Tailwind CSS v3 failed to compile opacity modifiers (`border-error/40`) when using hex CSS variables directly. | Migrated theme variables to RGB channel triplets (`rgb(var(--color-error) / <alpha-value>)`) in `tailwind.config.js` and `index.css`. | **FIXED** |
