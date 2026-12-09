from enum import Enum

from . import mfa


class AccessState(str, Enum):
    OK = "OK"
    MFA_NOT_SET_UP = "MFA_NOT_SET_UP"
    MFA_REQUIRED = "MFA_REQUIRED"
    INACTIVE = "INACTIVE"
    EMAIL_UNVERIFIED = "EMAIL_UNVERIFIED"
    PENDING = "PENDING"
    REJECTED = "REJECTED"
    SUSPENDED = "SUSPENDED"


def get_access_state(user):
    if not user.is_active:
        return AccessState.INACTIVE
    if user.role != user.Role.CUSTOMER:   # STAFF / TECH_ADMIN have no customer profile
        if not mfa.has_totp_device(user):               # no phone enrolled yet
            return AccessState.MFA_NOT_SET_UP
        verified = getattr(user, "is_verified", None)   # added by OTPMiddleware to request.user
        if verified is None or not verified():          # no proof of the second step means deny
            return AccessState.MFA_REQUIRED
        return AccessState.OK
    if not user.email_verified:
        return AccessState.EMAIL_UNVERIFIED
    profile = getattr(user, "customer_profile", None)  # None if no profile exists
    if profile is None:
        return AccessState.PENDING
    return {
        "APPROVED": AccessState.OK,
        "REJECTED": AccessState.REJECTED,
        "SUSPENDED": AccessState.SUSPENDED,
    }.get(profile.approval_status, AccessState.PENDING)  # unknown value means deny