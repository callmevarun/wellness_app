from base64 import b32encode                                         # authenticator apps expect base32 keys

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django_otp.plugins.otp_static.models import StaticDevice, StaticToken
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts import mfa

User = get_user_model()


class Command(BaseCommand):
    help = "Adds an authenticator phone to a STAFF or TECH_ADMIN account."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)                # which account
        parser.add_argument("--name", default="phone")               # label, e.g. "mom" or "dad"

    def handle(self, *args, **options):
        user = User.objects.filter(email=options["email"].strip().lower()).first()
        if user is None or not mfa.requires_mfa(user):
            raise CommandError("No STAFF or TECH_ADMIN account has that email.")

        device = TOTPDevice.objects.create(user=user, name=options["name"], confirmed=False)  # not trusted yet
        self.stdout.write(f"Setup key (type into the app, time-based): {b32encode(device.bin_key).decode()}")
        code = input("6-digit code shown by the app: ").replace(" ", "")  # remove any spaces     # proves the phone really has the key
        if not device.verify_token(code):
            device.delete()                                          # don't leave half-set-up devices behind
            raise CommandError("Wrong code. Nothing was saved; run the command again.")
        device.confirmed = True                                      # now it counts for login
        device.save(update_fields=["confirmed"])
        self.stdout.write(self.style.SUCCESS("Phone added."))

        if not StaticDevice.objects.filter(user=user).exists():      # issue recovery codes only the first time
            backup = StaticDevice.objects.create(user=user, name="recovery")
            self.stdout.write("Recovery codes (each works once, shown only now; write them down):")
            for _ in range(10):
                token = StaticToken.random_token()                   # cryptographically random
                backup.token_set.create(token=token)
                self.stdout.write(f"  {token}")