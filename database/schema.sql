-- ============================================================================
-- SmartHome — Intelligent Home Automation and Device Management System
-- Complete 3NF PostgreSQL / Supabase DDL Schema (12 Domain Tables)
-- ============================================================================

-- 1. users_user (Custom User extending AbstractUser)
CREATE TABLE users_user (
    id BIGSERIAL PRIMARY KEY,
    password VARCHAR(128) NOT NULL,
    last_login TIMESTAMPTZ NULL,
    is_superuser BOOLEAN NOT NULL DEFAULT FALSE,
    username VARCHAR(150) NOT NULL UNIQUE,
    first_name VARCHAR(150) NOT NULL DEFAULT '',
    last_name VARCHAR(150) NOT NULL DEFAULT '',
    is_staff BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    date_joined TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    email VARCHAR(100) NOT NULL UNIQUE,
    role VARCHAR(20) NOT NULL DEFAULT 'USER' CHECK (role IN ('USER', 'ADMIN')),
    phone_number VARCHAR(30) NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_user_role_active ON users_user (role, is_active);
CREATE INDEX idx_user_email ON users_user (email);

-- 2. users_user_settings (1-to-1 preferences & tariff)
CREATE TABLE users_user_settings (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL UNIQUE REFERENCES users_user(id) ON DELETE CASCADE,
    theme VARCHAR(10) NOT NULL DEFAULT 'dark' CHECK (theme IN ('dark', 'light')),
    timezone VARCHAR(64) NOT NULL DEFAULT 'UTC',
    temperature_unit VARCHAR(1) NOT NULL DEFAULT 'C' CHECK (temperature_unit IN ('C', 'F')),
    currency_symbol VARCHAR(8) NOT NULL DEFAULT '$',
    electricity_tariff_per_kwh NUMERIC(8, 4) NOT NULL DEFAULT 0.1500,
    notify_schedule_runs BOOLEAN NOT NULL DEFAULT TRUE,
    notify_offline_alerts BOOLEAN NOT NULL DEFAULT TRUE,
    notify_security_events BOOLEAN NOT NULL DEFAULT TRUE,
    dashboard_preferences JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_user_settings_tariff_nonneg CHECK (electricity_tariff_per_kwh >= 0)
);

-- 3. users_notification (Notification Center)
CREATE TABLE users_notification (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users_user(id) ON DELETE CASCADE,
    title VARCHAR(120) NOT NULL,
    message TEXT NOT NULL,
    level VARCHAR(15) NOT NULL DEFAULT 'INFO' CHECK (level IN ('INFO', 'SUCCESS', 'WARNING', 'ERROR')),
    category VARCHAR(20) NOT NULL DEFAULT 'SYSTEM' CHECK (category IN ('SCHEDULE', 'DEVICE_OFFLINE', 'SECURITY', 'SYSTEM')),
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_notif_user_read_dt ON users_notification (user_id, is_read, created_at DESC);

-- 4. devices_room
CREATE TABLE devices_room (
    id BIGSERIAL PRIMARY KEY,
    owner_id BIGINT NOT NULL REFERENCES users_user(id) ON DELETE CASCADE,
    name VARCHAR(80) NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    room_type VARCHAR(20) NOT NULL DEFAULT 'OTHER' CHECK (
        room_type IN ('LIVING_ROOM', 'BEDROOM', 'KITCHEN', 'BATHROOM', 'OFFICE', 'GARAGE', 'OUTDOOR', 'OTHER')
    ),
    icon VARCHAR(40) NOT NULL DEFAULT 'Home',
    floor VARCHAR(30) NOT NULL DEFAULT 'Ground Floor',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_room_owner_name UNIQUE (owner_id, name)
);
CREATE INDEX idx_room_owner_type ON devices_room (owner_id, room_type);

-- 5. devices_device_category
CREATE TABLE devices_device_category (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(60) NOT NULL UNIQUE,
    slug VARCHAR(60) NOT NULL UNIQUE,
    icon VARCHAR(40) NOT NULL DEFAULT 'Cpu',
    description TEXT NOT NULL DEFAULT '',
    default_power_watts NUMERIC(8, 2) NOT NULL DEFAULT 10.00,
    supported_device_type VARCHAR(20) NOT NULL DEFAULT 'OTHER' CHECK (
        supported_device_type IN ('LIGHT', 'FAN', 'AC', 'SMART_PLUG', 'OTHER')
    ),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_category_default_power_nonneg CHECK (default_power_watts >= 0)
);
CREATE INDEX idx_category_is_active ON devices_device_category (is_active);

-- 6. devices_device
CREATE TABLE devices_device (
    id BIGSERIAL PRIMARY KEY,
    room_id BIGINT NOT NULL REFERENCES devices_room(id) ON DELETE RESTRICT,
    category_id BIGINT NOT NULL REFERENCES devices_device_category(id) ON DELETE RESTRICT,
    name VARCHAR(100) NOT NULL,
    device_type VARCHAR(20) NOT NULL DEFAULT 'OTHER' CHECK (
        device_type IN ('LIGHT', 'FAN', 'AC', 'SMART_PLUG', 'OTHER')
    ),
    is_on BOOLEAN NOT NULL DEFAULT FALSE,
    connection_status VARCHAR(10) NOT NULL DEFAULT 'ONLINE' CHECK (connection_status IN ('ONLINE', 'OFFLINE')),
    power_rating_watts NUMERIC(8, 2) NOT NULL DEFAULT 10.00,
    current_state JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_favorite BOOLEAN NOT NULL DEFAULT FALSE,
    last_turned_on_at TIMESTAMPTZ NULL,
    last_updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_device_power_nonneg CHECK (power_rating_watts >= 0)
);
CREATE INDEX idx_device_room_type ON devices_device (room_id, device_type);
CREATE INDEX idx_device_conn_on ON devices_device (connection_status, is_on);
CREATE INDEX idx_device_fav ON devices_device (is_favorite);

-- 7. devices_device_settings (1-to-1 typed hardware/simulation config)
CREATE TABLE devices_device_settings (
    id BIGSERIAL PRIMARY KEY,
    device_id BIGINT NOT NULL UNIQUE REFERENCES devices_device(id) ON DELETE CASCADE,
    min_allowed_value NUMERIC(8, 2) NULL,
    max_allowed_value NUMERIC(8, 2) NULL,
    auto_off_minutes INTEGER NULL,
    supports_color BOOLEAN NOT NULL DEFAULT FALSE,
    supports_oscillation BOOLEAN NOT NULL DEFAULT FALSE,
    eco_mode_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    custom_config JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_dev_settings_auto_off_pos CHECK (auto_off_minutes IS NULL OR auto_off_minutes > 0)
);

-- 8. schedules_schedule
CREATE TABLE schedules_schedule (
    id BIGSERIAL PRIMARY KEY,
    owner_id BIGINT NOT NULL REFERENCES users_user(id) ON DELETE CASCADE,
    device_id BIGINT NOT NULL REFERENCES devices_device(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,
    action VARCHAR(20) NOT NULL DEFAULT 'TURN_ON' CHECK (action IN ('TURN_ON', 'TURN_OFF', 'TOGGLE', 'SET_STATE')),
    action_parameters JSONB NOT NULL DEFAULT '{}'::jsonb,
    timezone VARCHAR(64) NOT NULL DEFAULT 'UTC',
    recurrence_type VARCHAR(15) NOT NULL DEFAULT 'DAILY' CHECK (
        recurrence_type IN ('ONCE', 'DAILY', 'WEEKDAYS', 'WEEKENDS', 'WEEKLY')
    ),
    days_of_week JSONB NOT NULL DEFAULT '[]'::jsonb,
    scheduled_time TIME NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NULL,
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    next_execution_at TIMESTAMPTZ NULL,
    last_execution_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_sched_owner_enabled ON schedules_schedule (owner_id, is_enabled);
CREATE INDEX idx_sched_due ON schedules_schedule (is_enabled, next_execution_at);

-- 9. schedules_schedule_execution (Idempotent execution audit)
CREATE TABLE schedules_schedule_execution (
    id BIGSERIAL PRIMARY KEY,
    schedule_id BIGINT NOT NULL REFERENCES schedules_schedule(id) ON DELETE CASCADE,
    execution_key VARCHAR(120) NOT NULL UNIQUE,
    triggered_by VARCHAR(15) NOT NULL DEFAULT 'SCHEDULER' CHECK (triggered_by IN ('SCHEDULER', 'MANUAL')),
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ NULL,
    status VARCHAR(15) NOT NULL CHECK (status IN ('SUCCESS', 'FAILED', 'SKIPPED')),
    result_details TEXT NOT NULL DEFAULT '',
    previous_state JSONB NULL,
    new_state JSONB NULL
);
CREATE INDEX idx_sched_exec_sched_dt ON schedules_schedule_execution (schedule_id, started_at DESC);
CREATE INDEX idx_sched_exec_status_dt ON schedules_schedule_execution (status, started_at DESC);

-- 10. schedules_smart_routine
CREATE TABLE schedules_smart_routine (
    id BIGSERIAL PRIMARY KEY,
    owner_id BIGINT NOT NULL REFERENCES users_user(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    icon VARCHAR(40) NOT NULL DEFAULT 'Sparkles',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_run_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_routine_owner_name UNIQUE (owner_id, name)
);

-- 11. schedules_routine_action
CREATE TABLE schedules_routine_action (
    id BIGSERIAL PRIMARY KEY,
    routine_id BIGINT NOT NULL REFERENCES schedules_smart_routine(id) ON DELETE CASCADE,
    device_id BIGINT NOT NULL REFERENCES devices_device(id) ON DELETE CASCADE,
    "order" INTEGER NOT NULL DEFAULT 0,
    action VARCHAR(20) NOT NULL DEFAULT 'TURN_ON' CHECK (action IN ('TURN_ON', 'TURN_OFF', 'TOGGLE', 'SET_STATE')),
    action_parameters JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX idx_routine_action_routine ON schedules_routine_action (routine_id, "order");

-- 12. history_device_log (Audit trail preserving snapshots on device deletion)
CREATE TABLE history_device_log (
    id BIGSERIAL PRIMARY KEY,
    owner_id BIGINT NOT NULL REFERENCES users_user(id) ON DELETE CASCADE,
    device_id BIGINT NULL REFERENCES devices_device(id) ON DELETE SET NULL,
    device_name_snapshot VARCHAR(100) NOT NULL,
    room_name_snapshot VARCHAR(80) NOT NULL DEFAULT '',
    actor_id BIGINT NULL REFERENCES users_user(id) ON DELETE SET NULL,
    source VARCHAR(20) NOT NULL DEFAULT 'WEB_MANUAL' CHECK (
        source IN ('WEB_MANUAL', 'SCHEDULE', 'ROUTINE', 'BULK_CONTROL', 'SIMULATION', 'ADMIN', 'AUTH')
    ),
    action VARCHAR(80) NOT NULL,
    previous_state JSONB NULL,
    new_state JSONB NULL,
    status VARCHAR(15) NOT NULL DEFAULT 'SUCCESS' CHECK (status IN ('SUCCESS', 'FAILED')),
    error_detail TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_devlog_owner_dt ON history_device_log (owner_id, created_at DESC);
CREATE INDEX idx_devlog_owner_src_st ON history_device_log (owner_id, source, status);
CREATE INDEX idx_devlog_device_dt ON history_device_log (device_id, created_at DESC);

-- 13. history_energy_record (Simulated energy estimates)
CREATE TABLE history_energy_record (
    id BIGSERIAL PRIMARY KEY,
    owner_id BIGINT NOT NULL REFERENCES users_user(id) ON DELETE CASCADE,
    device_id BIGINT NULL REFERENCES devices_device(id) ON DELETE SET NULL,
    device_name_snapshot VARCHAR(100) NOT NULL,
    room_id BIGINT NULL REFERENCES devices_room(id) ON DELETE SET NULL,
    room_name_snapshot VARCHAR(80) NOT NULL,
    period_start TIMESTAMPTZ NOT NULL,
    period_end TIMESTAMPTZ NOT NULL,
    power_watts NUMERIC(8, 2) NOT NULL CHECK (power_watts >= 0),
    duration_hours NUMERIC(10, 4) NOT NULL CHECK (duration_hours >= 0),
    energy_kwh NUMERIC(12, 6) NOT NULL CHECK (energy_kwh >= 0),
    tariff_per_kwh NUMERIC(8, 4) NOT NULL DEFAULT 0.1500,
    estimated_cost NUMERIC(10, 4) NOT NULL DEFAULT 0.0000,
    calculation_source VARCHAR(25) NOT NULL DEFAULT 'SIMULATED_SESSION' CHECK (
        calculation_source IN ('SIMULATED_SESSION', 'SCHEDULED_RUN', 'DAILY_ROLLUP')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_energy_owner_period ON history_energy_record (owner_id, period_start, period_end);
CREATE INDEX idx_energy_device_start ON history_energy_record (device_id, period_start);
CREATE INDEX idx_energy_room_start ON history_energy_record (room_id, period_start);
