from django.contrib.auth.base_user import BaseUserManager


class CustomUserManager(BaseUserManager):

    def _create_user(self, email, password, **extra_fields):
        if not email or not email.strip():
            raise ValueError("Email is required")
        if not password:
            raise ValueError("Password is required")

        role = extra_fields.get("role")
        if role not in self.model.Role.values:
            raise ValueError("A valid user role is required")

        email = self.normalize_email(email.strip()).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        is_staff = extra_fields.get("is_staff", False)
        is_superuser = extra_fields.get("is_superuser", False)

        if type(is_staff) is not bool or is_staff:
            raise ValueError("Regular users cannot have Django staff privileges")
        if type(is_superuser) is not bool or is_superuser:
            raise ValueError("Regular users cannot have superuser privileges")
        if extra_fields.get("role") == self.model.Role.TECH_ADMIN:
            raise ValueError("Technical admin accounts must use create_superuser")

        extra_fields["is_staff"] = False
        extra_fields["is_superuser"] = False
        return self._create_user(email, password, **extra_fields)

    # NEW: Django's login calls this to find a user by the typed email
    def get_by_natural_key(self, email):
        # same cleanup as at save time; exact match can use the unique index
        return self.get(email=email.strip().lower())

    # NEW: the only method the registration endpoint should call
    def create_customer(self, email, password, **extra_fields):
        extra_fields["role"] = self.model.Role.CUSTOMER  # overwrite whatever the caller sent
        return self.create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        if not password:
            raise ValueError("Superuser must have a password")
        if "is_staff" in extra_fields and type(extra_fields["is_staff"]) is not bool:
            raise ValueError("is_staff must be a boolean")
        if "is_superuser" in extra_fields and type(extra_fields["is_superuser"]) is not bool:
            raise ValueError("is_superuser must be a boolean")
        if extra_fields.get("is_staff", True) is not True:
            raise ValueError("Superuser must have is_staff=True")
        if extra_fields.get("is_superuser", True) is not True:
            raise ValueError("Superuser must have is_superuser=True")
        if extra_fields.get("role", self.model.Role.TECH_ADMIN) != self.model.Role.TECH_ADMIN:
            raise ValueError("Superuser must have role=TECH_ADMIN")

        extra_fields["is_staff"] = True
        extra_fields["is_superuser"] = True
        extra_fields["role"] = self.model.Role.TECH_ADMIN
        return self._create_user(email, password, **extra_fields)