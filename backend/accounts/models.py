import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower  # NEW: SQL LOWER(), used inside a constraint

from .managers import CustomUserManager


class User(AbstractUser):

    class Role(models.TextChoices):
        STAFF = "STAFF", "Staff"
        CUSTOMER = "CUSTOMER", "Customer"
        TECH_ADMIN = "TECH_ADMIN", "Technical Admin"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = None
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=Role.choices)
    email_verified = models.BooleanField(default=False)
    # Google's permanent user id; NULL for password-only accounts (many NULLs don't break "unique")
    google_sub = models.CharField(max_length=255, unique=True, null=True, blank=True)

    objects = CustomUserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(role__in=["STAFF", "CUSTOMER", "TECH_ADMIN"]),
                name="accounts_user_valid_role",
            ),
            models.CheckConstraint(
                condition=(
                    Q(role="TECH_ADMIN", is_staff=True, is_superuser=True)
                    | (
                        Q(role__in=["STAFF", "CUSTOMER"])
                        & Q(is_staff=False, is_superuser=False)
                    )
                ),
                name="accounts_user_role_privilege_consistency",
            ),
            # NEW: the database itself rejects any row whose email isn't already lowercase
            models.CheckConstraint(
                condition=Q(email=Lower("email")),
                name="accounts_user_email_lowercase",
            ),
        ]

    # NEW: runs on every save(), so even code that skips the manager stores clean emails
    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()  # remove stray spaces, force lowercase
        super().save(*args, **kwargs)            # then do Django's normal save

    def __str__(self):
        return self.email