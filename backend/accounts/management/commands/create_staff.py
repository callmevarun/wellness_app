import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email

User = get_user_model()


class Command(BaseCommand):
    help = "Creates the shared STAFF account used by the coaches (both parents)."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True, help="Login email for the shared staff account.")
        parser.add_argument(
            "--allow-additional",
            action="store_true",
            help="Create another STAFF account even though one already exists.",
        )

    def handle(self, *args, **options):
        email = options["email"].strip().lower()

        try:
            validate_email(email)
        except ValidationError:
            raise CommandError("That is not a valid email address.")

        if User.objects.filter(email=email).exists():
            raise CommandError("An account with this email already exists.")

        # The plan is ONE shared staff account, so a second one needs a deliberate flag
        if User.objects.filter(role=User.Role.STAFF).exists() and not options["allow_additional"]:
            raise CommandError(
                "A STAFF account already exists. The plan is one shared account; "
                "use --allow-additional only if you really want another."
            )

        # The password is typed at a hidden prompt, never as an argument:
        # arguments end up in the shell history
        password = getpass.getpass("Password: ")
        confirm = getpass.getpass("Password (again): ")
        if password != confirm:
            raise CommandError("The two passwords do not match.")

        try:
            # Same rules as registration, and no "bypass" option like createsuperuser has
            validate_password(password, user=User(email=email))
        except ValidationError as exc:
            raise CommandError("Password rejected: " + " ".join(exc.messages))

        # create_user keeps is_staff and is_superuser False: STAFF is a business role, not Django admin access
        User.objects.create_user(email, password, role=User.Role.STAFF, email_verified=True)

        self.stdout.write(self.style.SUCCESS(f"Staff account created for {email}."))
        self.stdout.write(self.style.WARNING(
            f"This account cannot log in until a phone is added. Next run:  python manage.py enroll_totp --email {email}"
        ))