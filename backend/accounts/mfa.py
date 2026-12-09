from django.db import transaction
from django_otp import devices_for_user, login as otp_login          # otp_login marks THIS session as verified
from django_otp.plugins.otp_static.models import StaticDevice        # holds the one-time recovery codes
from django_otp.plugins.otp_totp.models import TOTPDevice            # holds an authenticator-app secret


def requires_mfa(user):
    return user.role in (user.Role.STAFF, user.Role.TECH_ADMIN)      # customers don't use MFA


def has_totp_device(user):
    return TOTPDevice.objects.filter(user=user, confirmed=True).exists()   # unconfirmed phones don't count


def recovery_codes_remaining(user):
    return sum(d.token_set.count() for d in StaticDevice.objects.filter(user=user))  # used codes are deleted


def verify_code(request, code):
    """Returns (device, "totp" or "recovery"), or (None, None) if the code is wrong."""
    code = code.replace(" ", "").lower()                             # forgive "123 456" and capital letters
    with transaction.atomic():                                       # needed for the row lock below
        # for_verify=True locks the device rows, so one code can't be used by two requests at once
        for device in devices_for_user(request.user, confirmed=True, for_verify=True):
            if device.verify_token(code):                            # also enforces replay and retry limits
                otp_login(request._request, device)                  # remember "second step done" in the session
                kind = "recovery" if isinstance(device, StaticDevice) else "totp"
                return device, kind
    return None, None