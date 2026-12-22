"""URL routes for Authentication, Settings, Notifications, and Admin endpoints."""
from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    AdminActivityListView,
    AdminStatisticsView,
    AdminUserDetailView,
    AdminUserListView,
    ChangePasswordView,
    ForgotPasswordView,
    LoginView,
    LogoutView,
    NotificationListView,
    NotificationMarkAllReadView,
    NotificationMarkReadView,
    ProfileView,
    RegisterView,
    UserSettingsView,
)

auth_urlpatterns = [
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("token/refresh/", TokenRefreshView.as_view(), name="auth-token-refresh"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("profile/", ProfileView.as_view(), name="auth-profile"),
    path("change-password/", ChangePasswordView.as_view(), name="auth-change-password"),
    path("forgot-password/", ForgotPasswordView.as_view(), name="auth-forgot-password"),
]

settings_urlpatterns = [
    path("", UserSettingsView.as_view(), name="user-settings"),
]

notification_urlpatterns = [
    path("", NotificationListView.as_view(), name="notification-list"),
    path("read-all/", NotificationMarkAllReadView.as_view(), name="notification-read-all"),
    path("<int:pk>/read/", NotificationMarkReadView.as_view(), name="notification-mark-read"),
]

admin_urlpatterns = [
    path("users/", AdminUserListView.as_view(), name="admin-users-list"),
    path("users/<int:pk>/", AdminUserDetailView.as_view(), name="admin-users-detail"),
    path("statistics/", AdminStatisticsView.as_view(), name="admin-statistics"),
    path("activity/", AdminActivityListView.as_view(), name="admin-activity"),
]
