from enum import Enum


class AccessState(str, Enum):
    OK = "OK"
    INACTIVE = "INACTIVE"
    EMAIL_UNVERIFIED = "EMAIL_UNVERIFIED"
    PENDING = "PENDING"
    REJECTED = "REJECTED"
    SUSPENDED = "SUSPENDED"


def get_access_state(user):
    if not user.is_active:
        return AccessState.INACTIVE
    if user.role != user.Role.CUSTOMER:   # STAFF / TECH_ADMIN have no customer profile
        return AccessState.OK             # MFA check will be added here later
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