from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from customers import services as customer_services
from customers.models import CustomerProfile, CustomerStatusHistory
User = get_user_model()

VERIFY_SALT = "accounts.email-verification"        # makes these tokens unusable for any other purpose
VERIFY_MAX_AGE = 60 * 60 * 24 * 2                  # a verification link works for 2 days


class InvalidToken(Exception):
    """The verification link is wrong, tampered with, or expired."""


def make_verification_token(user):
    # Signed, not encrypted: it carries the user id and email, and nobody can forge it
    return signing.dumps({"uid": str(user.pk), "email": user.email}, salt=VERIFY_SALT)


def send_verification_email(user):
    link = f"{settings.FRONTEND_URL}/verify-email?token={make_verification_token(user)}"
    send_mail(
        subject="Verify your email",
        message=f"Welcome! Please verify your email by opening this link:\n\n{link}\n\nIt expires in 2 days.",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )


def send_already_registered_email(email):
    send_mail(
        subject="You already have an account",
        message="Someone tried to register with this email, but an account already exists. "
                "If it was you, just log in. If not, you can ignore this message.",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
    )


def register_customer(email, password):
    """
    Creates the user, a PENDING profile and the first history row, all or nothing.
    Returns the new user, or None if the email was already registered. The caller
    answers the same way in both cases so nobody can probe which emails exist.
    """
    email = email.strip().lower()
    try:
        with transaction.atomic():                                  # all three rows, or none
            user = User.objects.create_customer(email, password)    # role is forced to CUSTOMER
            profile = CustomerProfile.objects.create(user=user)     # status defaults to PENDING
            CustomerStatusHistory.objects.create(
                customer=profile,
                old_status=None,
                new_status=CustomerProfile.ApprovalStatus.PENDING,
                source=CustomerStatusHistory.Source.CUSTOMER,
                changed_by=user,
                reason="Registered",
            )
    except IntegrityError:
        if User.objects.filter(email=email).exists():               # the email was already taken
            send_already_registered_email(email)
            return None
        raise                                                       # some other problem: don't hide it
    send_verification_email(user)                                   # sent after the rows are saved
    return user


def verify_email_token(token, max_age=VERIFY_MAX_AGE):
    try:
        data = signing.loads(token, salt=VERIFY_SALT, max_age=max_age)
    except signing.BadSignature:                                    # also covers expired tokens
        raise InvalidToken()
    user = User.objects.filter(pk=data.get("uid"), email=data.get("email")).first()
    if user is None:                                                # the email changed since the link was sent
        raise InvalidToken()
    if not user.email_verified:
        with transaction.atomic():                                  # verification and the staff alert together
            user.email_verified = True
            user.save(update_fields=["email_verified"])
            profile = getattr(user, "customer_profile", None)
            if profile is not None:
                customer_services.notify_staff_if_ready(profile)    # fires only if the details are already complete
    return user


def resend_verification(email):
    user = User.objects.filter(email=email.strip().lower()).first()
    if user is not None and user.role == User.Role.CUSTOMER and not user.email_verified:
        send_verification_email(user)                               # silently does nothing otherwise
RESET_EMAILS_PER_ADDRESS_PER_HOUR = 3             # stops someone mail-bombing a victim from many IP addresses


class InvalidResetLink(Exception):
    """The reset link is wrong, tampered with, already used, or expired."""


class PasswordRejected(Exception):
    """The new password is not acceptable; .messages says why."""

    def __init__(self, messages):
        super().__init__(" ".join(messages))
        self.messages = messages


def request_password_reset(email):
    """Sends a reset link if the account exists and is active. Says nothing either way."""
    email = email.strip().lower()
    user = User.objects.filter(email=email, is_active=True).first()
    if user is None:
        return                                                      # unknown or disabled: do nothing, reveal nothing

    key = f"password-reset-count:{email}"
    cache.add(key, 0, 60 * 60)                                      # start a one-hour counter if there isn't one
    if cache.incr(key) > RESET_EMAILS_PER_ADDRESS_PER_HOUR:
        return                                                      # too many for this address; stay silent

    uid = urlsafe_base64_encode(force_bytes(user.pk))               # which account
    token = default_token_generator.make_token(user)                # proof; dies when the password changes or the user logs in
    link = f"{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}"
    send_mail(
        subject="Reset your password",
        message=f"Someone asked to reset the password for this account. To choose a new one, open:\n\n{link}\n\n"
                "The link works once and expires in 1 hour. If this wasn't you, ignore this message.",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )


def _user_from_uid(uid):
    try:
        pk = urlsafe_base64_decode(uid).decode()
        return User.objects.filter(pk=pk, is_active=True).first()
    except (ValueError, TypeError, OverflowError, UnicodeDecodeError, DjangoValidationError):
        return None                                                 # garbage in the link


def confirm_password_reset(uid, token, new_password):
    user = _user_from_uid(uid)
    if user is None or not default_token_generator.check_token(user, token):
        raise InvalidResetLink()

    if user.check_password(new_password):
        raise PasswordRejected(["The new password must be different from the current one."])
    try:
        validate_password(new_password, user=user)                  # the same rules as registration
    except DjangoValidationError as exc:
        raise PasswordRejected(list(exc.messages))                  # the link stays valid so they can try again

    user.set_password(new_password)
    user.save(update_fields=["password"])                           # changing the password signs out every existing session
    send_mail(
        subject="Your password was changed",
        message="The password for your account was just changed. If this wasn't you, contact the administrator immediately.",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )
    return user