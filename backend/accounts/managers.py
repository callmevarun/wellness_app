
from django.contrib.auth.base_user import BaseUserManager


class CustomUserManager(BaseUserManager):

    def _create_user(self, email, password, **extra_fields):

        if not email:
            raise ValueError("Email is required")

        if not extra_fields.get("role"):
            raise ValueError("User role is required")

        email = self.normalize_email(email.strip())

        user = self.model(
            email=email,
            **extra_fields
        )
        if not email:
            raise ValueError("Password is required")
        user.set_password(password)
        user.save(using=self._db)

        return user

    def create_user(self, email, password=None, **extra_fields):

        if extra_fields.get("is_staff") is True:
            raise ValueError("Use create_superuser for privileged accounts")

        if extra_fields.get("is_superuser") is True:
            raise ValueError("Use create_superuser for privileged accounts")

        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)

        return self._create_user(
            email,
            password,
            **extra_fields
        )

    def create_superuser(self, email, password=None, **extra_fields):

        if not password:
            raise ValueError("Superuser must have a password")

        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", "STAFF")

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True")

        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True")

        if extra_fields.get("role") != "STAFF":
            raise ValueError("Superuser must have role=STAFF")

        return self._create_user(
            email,
            password,
            **extra_fields
        )
