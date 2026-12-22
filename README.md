# SmartHome — Intelligent Home Automation and Device Management System

**SmartHome** is a production-grade, full-stack smart home automation platform featuring strict separation between a **Django 5.2 + DRF REST API** (`backend/`) and a **React 18 + Vite + Tailwind CSS SPA** (`frontend/`), backed by a **3NF normalized database** (zero-config SQLite locally, Supabase PostgreSQL production-ready).

> **Simulation Transparency:** All IoT device controls, connection drops (`ONLINE`/`OFFLINE`), and energy consumption metrics are software-simulated and explicitly labeled throughout the UI and API.

---

## Key Features
- **Authentication & RBAC:** Custom `User` model (`USER` / `ADMIN`), PBKDF2 hashing, SimpleJWT access/refresh rotation with token blacklisting on logout, object-level ownership isolation, and one-click Demo login helpers.
- **Rooms & Safe Deletion Policy:** Create, edit, filter rooms; deleting a non-empty room is blocked (`409 Conflict`) unless the user chooses **Reassign Devices** or **Cascade Delete** (preserving audit snapshots).
- **Simulated Device Control & Fault Handling:**
  - `LIGHT`: Power, Brightness (`0–100%`), Color Temperature (`2000–6500K`), Hex color presets.
  - `FAN`: Power, Speed (`1–5`), Oscillation toggle.
  - `AC`: Power, Temperature (`16–30°C`, shown in °C/°F), Mode (`cool`, `heat`, `dry`, `fan`, `auto`), Fan speed.
  - `SMART_PLUG` / `OTHER`: Power, wattage rating, favorite pinning, bulk actions.
  - Simulated `ONLINE` / `OFFLINE` toggle; offline commands are rejected with `409 Conflict`, logged as `FAILED`, and raise a warning notification.
- **Idempotent Scheduling & Smart Routines:** `ONCE`, `DAILY`, `WEEKDAYS`, `WEEKENDS`, `WEEKLY` schedules with timezone-aware `next_execution_at`, unique `execution_key` idempotency, `run_schedules` management command, Vercel Cron endpoint (`/api/schedules/run-due/`), and multi-device Smart Routines.
- **Energy Analytics (Simulated):** `kWh = Power (W) × Operating time (hours) ÷ 1,000`, live active-session accumulation, Recharts Area/Bar/Donut visualizations, period comparisons, insights, and CSV export.
- **Activity History & Notification Center:** Expandable JSON state-diff viewer, multi-field filters, pagination, CSV export, and top-bar unread alert bell popover.
- **Admin Console (`ADMIN` only):** Platform KPIs, 7-day activity chart, database health probe, user search/activate/deactivate/role controls, device category catalog CRUD, and global audit logs.
- **Dark & Light Themes:** Refined RGB CSS design tokens persisted per user in `UserSettings`.

---

## Seeded Demo Credentials
After running `python manage.py seed_demo_data`:

| Role | Username | Email | Password |
|---|---|---|---|
| **Administrator** | `admin` | `admin@smarthome.com` | `Admin@12345` |
| **Normal User** | `demo_user` | `user@smarthome.com` | `User@12345` |
| **Secondary User** *(isolation test)* | `alice` | `alice@smarthome.com` | `Alice@12345` |

---

## Local Development Setup

### 1. Backend (`backend/`)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo_data
python manage.py runserver
```
- API Base: `http://127.0.0.1:8000/api/`
- Interactive Swagger UI: `http://127.0.0.1:8000/api/docs/`
- Optional background scheduler runner: `python manage.py run_schedules --loop --interval 30`

### 2. Frontend (`frontend/`)
```bash
cd frontend
npm install
npm run dev
```
- Web App: `http://localhost:5173`

### 3. Automated Tests
```bash
cd backend
source .venv/bin/activate
python manage.py test users.tests_functional users.tests_unit --verbosity=2
```
All **32 tests** (`TC01`–`TC20` functional + 12 unit/edge tests) pass.

---

## Course Deliverables & Documentation
- **D-1 SRS:** [`docs/SRS.md`](docs/SRS.md)
- **D-2 System Design Report:** [`docs/System_Design_Report.md`](docs/System_Design_Report.md)
- **D-3 Test Report:** [`docs/Test_Report.md`](docs/Test_Report.md)
- **API & Kotlin Android Guide:** [`docs/API_Documentation.md`](docs/API_Documentation.md)
- **D-4 Presentation Outline & Defense Q&A:** [`docs/Presentation_Outline.md`](docs/Presentation_Outline.md)
- **3NF SQL Schema:** [`database/schema.sql`](database/schema.sql) & [`database/database_documentation.md`](database/database_documentation.md)

---

## Vercel + Supabase Deployment Guide (Pre-Configured)
1. **Supabase PostgreSQL:** Create a Supabase project, copy the Transaction Pooler URI (`port 6543`, `?sslmode=require`). Optionally apply `database/schema.sql` or let Django `migrate` create all tables.
2. **Backend on Vercel:** Deploy `backend/` using the pre-configured `backend/vercel.json`. Set env vars from `backend/.env.example`: `SECRET_KEY`, `DEBUG=False`, `DATABASE_URL`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `CRON_SECRET`.
3. **Frontend on Vercel:** Deploy `frontend/` using the pre-configured `frontend/vercel.json`. Set `VITE_API_BASE_URL=https://<backend-domain>.vercel.app/api`.

---

## Open-Source Libraries & Citations
- **Backend:** Django 5, Django REST Framework, `djangorestframework-simplejwt`, `django-cors-headers`, `django-filter`, `drf-spectacular`, `dj-database-url`, `psycopg2-binary`, `whitenoise`, `python-dotenv`.
- **Frontend:** React 18, Vite, React Router v6, Tailwind CSS, `lucide-react`, `recharts`, `axios`.
