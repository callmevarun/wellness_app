from rest_framework.permissions import BasePermission

from accounts.access import AccessState, get_access_state


class IsCustomerWithOpenAccount(BasePermission):
    """
    For endpoints a customer needs before they are approved (for example adding
    their details). Staff and technical admins are refused, and so are rejected,
    suspended and inactive customers.
    """

    allowed_states = {AccessState.EMAIL_UNVERIFIED, AccessState.PENDING, AccessState.OK}

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.role == user.Role.CUSTOMER               # staff and admins are refused
            and get_access_state(user) in self.allowed_states
        )