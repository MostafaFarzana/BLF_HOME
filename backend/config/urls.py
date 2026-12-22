"""Main URL configuration for SmartHome Backend API."""
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

from devices.urls import (
    admin_category_urlpatterns,
    category_urlpatterns,
    device_urlpatterns,
    room_urlpatterns,
)
from history.urls import dashboard_urlpatterns, energy_urlpatterns, history_urlpatterns
from schedules.urls import routine_urlpatterns, schedule_urlpatterns
from users.urls import admin_urlpatterns, auth_urlpatterns, notification_urlpatterns, settings_urlpatterns


def health_check(request):
    return JsonResponse(
        {
            "service": "SmartHome API",
            "status": "ok",
            "version": "1.0.0",
            "simulated_environment": True,
        }
    )


urlpatterns = [
    path("", health_check, name="root-health"),
    path("api/health/", health_check, name="api-health"),
    path("django-admin/", admin.site.urls),
    # OpenAPI 3 Schema & Interactive Documentation
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    # Domain API Routes
    path("api/auth/", include(auth_urlpatterns)),
    path("api/settings/", include(settings_urlpatterns)),
    path("api/notifications/", include(notification_urlpatterns)),
    path("api/rooms/", include(room_urlpatterns)),
    path("api/device-categories/", include(category_urlpatterns)),
    path("api/devices/", include(device_urlpatterns)),
    path("api/schedules/", include(schedule_urlpatterns)),
    path("api/routines/", include(routine_urlpatterns)),
    path("api/dashboard/", include(dashboard_urlpatterns)),
    path("api/history/", include(history_urlpatterns)),
    path("api/energy/", include(energy_urlpatterns)),
    # Administration APIs (Strictly IsAdminRole)
    path("api/admin/categories/", include(admin_category_urlpatterns)),
    path("api/admin/", include(admin_urlpatterns)),
]
