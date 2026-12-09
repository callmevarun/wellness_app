"""Test helper only: logs a STAFF / TECH_ADMIN user in through both steps."""
from django.contrib.auth import get_user_model
from django_otp.oath import totp                                     # computes the code a phone would show
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework.test import APIClient


def current_code(device):
    value = totp(device.bin_key, step=device.step, t0=device.t0, digits=device.digits)
    return str(value).zfill(device.digits)                           # keep leading zeros


def add_device(user):
    return TOTPDevice.objects.create(user=user, name="test")         # confirmed by default


def mfa_client(email, password):
    user = get_user_model().objects.get(email=email)
    device = add_device(user)                                        # a fresh, confirmed phone
    client = APIClient()
    client.post("/api/auth/login/", {"email": email, "password": password}, format="json")  # step 1
    response = client.post("/api/auth/mfa/verify/", {"code": current_code(device)}, format="json")  # step 2
    assert response.status_code == 200, response.content             # fail loudly if setup is broken
    return client