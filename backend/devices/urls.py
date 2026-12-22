"""URL routing for Rooms, DeviceCategories, Devices, and Admin Categories."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import AdminDeviceCategoryViewSet, DeviceCategoryListView, DeviceViewSet, RoomViewSet

room_router = DefaultRouter()
room_router.register(r"", RoomViewSet, basename="room")

device_router = DefaultRouter()
device_router.register(r"", DeviceViewSet, basename="device")

admin_category_router = DefaultRouter()
admin_category_router.register(r"", AdminDeviceCategoryViewSet, basename="admin-category")

room_urlpatterns = [path("", include(room_router.urls))]
device_urlpatterns = [path("", include(device_router.urls))]
category_urlpatterns = [path("", DeviceCategoryListView.as_view(), name="device-category-list")]
admin_category_urlpatterns = [path("", include(admin_category_router.urls))]
