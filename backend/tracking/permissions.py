from rest_framework.permissions import BasePermission

from accounts.access import AccessState, get_access_state


class IsApprovedCustomer(BasePermission):
    """Dose reporting is for approved customers only: staff, admins and pending or suspended customers are refused."""

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.role == user.Role.CUSTOMER
            and get_access_state(user) == AccessState.OK
        )