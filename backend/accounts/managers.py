
from django.contrib.auth.base_user import BaseUserManager


class CustomUserManager(BaseUserManager):

    def _create_user(self, email, password, **extra_fields):

        if not email:
            raise ValueError("Email is required")

        if not password:
            raise ValueError("Password is required")

        role = extra_fields.get("role")

        valid_roles = self.model.Role.values

        if role not in valid_roles:
            raise ValueError("A valid user role is required")

        email = self.normalize_email(email.strip()).lower()

        user = self.model(
            email=email,
            **extra_fields
        )

        user.set_password(password)
        user.save(using=self._db)

        return user

    def create_user(self, email, password=None, **extra_fields):

        if extra_fields.get("is_staff") is True:
            raise ValueError(
                "Use create_superuser for privileged accounts"
            )

        if extra_fields.get("is_superuser") is True:
            raise ValueError(
                "Use create_superuser for privileged accounts"
            )

        if extra_fields.get("role") == self.model.Role.TECH_ADMIN:
            raise ValueError(
                "Technical admin accounts must use create_superuser"
            )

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
        extra_fields.setdefault(
            "role",
            self.model.Role.TECH_ADMIN
        )

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True")

        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True")

        if extra_fields.get("role") != self.model.Role.TECH_ADMIN:
            raise ValueError(
                "Superuser must have role=TECH_ADMIN"
            )

        return self._create_user(
            email,
            password,
            **extra_fields
        )
