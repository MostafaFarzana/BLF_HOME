# SmartHome REST API Documentation & Android Integration Guide

## 1. Base URL & Interactive Docs
- **Local Development Base URL:** `http://127.0.0.1:8000/api`
- **Swagger UI (Interactive):** `http://127.0.0.1:8000/api/docs/`
- **ReDoc:** `http://127.0.0.1:8000/api/redoc/`
- **OpenAPI 3 Schema JSON/YAML:** `http://127.0.0.1:8000/api/schema/`

## 2. Authentication Header
All protected endpoints require a JWT access token obtained from `/api/auth/login/` or `/api/auth/register/`:
```http
Authorization: Bearer <access_token>
Content-Type: application/json
```

### Example: Login
```json
// POST /api/auth/login/
{
  "username": "demo_user",
  "password": "User@12345"
}
```
Response (`200 OK`):
```json
{
  "access": "<jwt-access-token>",
  "refresh": "<jwt-refresh-token>",
  "user": {
    "id": 2,
    "username": "demo_user",
    "email": "user@smarthome.com",
    "role": "USER"
  }
}
```

### Example: Control Device (`POST /api/devices/{id}/control/`)
Light request:
```json
{ "is_on": true, "brightness": 85, "color_temp": 4000, "color": "#FFFFFF" }
```
Fan request:
```json
{ "is_on": true, "speed": 4, "oscillation": true }
```
AC request:
```json
{ "is_on": true, "temperature": 22, "mode": "cool", "fan_speed": "auto" }
```
Offline device response (`409 Conflict`):
```json
{
  "error": "device_offline",
  "detail": "Device 'Garage Entry Sensor' is currently simulated offline and cannot accept commands."
}
```

## 3. Kotlin Android Client Integration Guide
The SmartHome Django REST API is 100% compatible with Kotlin Android clients (Retrofit + OkHttp).

1. **Base URL Configuration (`build.gradle.kts`):**
   - Android Emulator -> Localhost: `http://10.0.2.2:8000/api/`
   - Production Vercel URL: `https://<your-backend>.vercel.app/api/`
2. **JWT Interceptor Lifecycle:**
   - Attach `Authorization: Bearer <accessToken>` on every request via an OkHttp `Interceptor`.
   - On HTTP `401`, synchronously call `POST /api/auth/token/refresh/` with `refreshToken` using an OkHttp `Authenticator`, save the rotated pair in `EncryptedSharedPreferences`, and retry once.
3. **Room & Device Synchronization:**
   - Call `GET /api/rooms/` and `GET /api/devices/?page_size=100` to populate the mobile dashboard.
4. **Mapping Android `SpeechRecognizer` Voice Commands:**
   - `"Turn on living room light"` → match device by `room_name` + `name` → `POST /api/devices/{id}/control/` with `{"is_on": true}`.
   - `"Set bedroom fan speed to 4"` → `POST /api/devices/{id}/control/` with `{"is_on": true, "speed": 4}`.
   - `"Set living room AC to 22 degrees"` → `POST /api/devices/{id}/control/` with `{"is_on": true, "temperature": 22, "mode": "cool"}`.
