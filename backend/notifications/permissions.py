from rest_framework.permissions import BasePermission

from accounts.access import AccessState, get_access_state


class CanReadOwnNotifications(BasePermission):
    """
    Staff (after the phone code) and customers. A customer who is pending, rejected or suspended must still be able
    to read the message that says so, so only unverified or inactive customers are refused. Technical admins have none.
    """

    customer_states = {AccessState.PENDING, AccessState.OK, AccessState.REJECTED, AccessState.SUSPENDED}

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        state = get_access_state(user)
        if user.role == user.Role.STAFF:
            return state == AccessState.OK
        if user.role == user.Role.CUSTOMER:
            return state in self.customer_states
        return False