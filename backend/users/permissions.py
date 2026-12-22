"""RBAC and object-level permission classes for SmartHome API."""
from rest_framework.permissions import BasePermission


class IsAdminRole(BasePermission):
    """Grants access strictly to authenticated users with role == ADMIN or is_superuser."""

    message = "Administrator privileges are required to perform this action."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and (getattr(user, "role", None) == "ADMIN" or user.is_superuser)
        )


class IsOwner(BasePermission):
    """Object-level permission ensuring the authenticated user owns the resource."""

    message = "You do not have permission to access this resource."

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if hasattr(obj, "owner_id"):
            return obj.owner_id == user.id
        if hasattr(obj, "user_id"):
            return obj.user_id == user.id
        if hasattr(obj, "room") and hasattr(obj.room, "owner_id"):
            return obj.room.owner_id == user.id
        return False


class IsOwnerOrAdmin(BasePermission):
    """Object-level permission granting access to resource owner or ADMIN role."""

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if getattr(user, "role", None) == "ADMIN" or user.is_superuser:
            return True
        return IsOwner().has_object_permission(request, view, obj)
