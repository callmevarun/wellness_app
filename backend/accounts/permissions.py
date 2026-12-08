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
class IsStaffRole(HasApprovedAccess):
    """
    Business actions on customers are for the STAFF role only. A technical admin
    passes the access check but is refused here, keeping technical and business
    access separate.
    """

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role == request.user.Role.STAFF