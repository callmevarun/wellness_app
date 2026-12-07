from rest_framework.permissions import BasePermission

from .access import AccessState, get_access_state


class HasApprovedAccess(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and get_access_state(user) == AccessState.OK
        )