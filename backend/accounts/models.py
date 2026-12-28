from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models


class UserManager(BaseUserManager):
    def create_user(self, roll_no: str, name: str, password: str | None = None, **extra_fields):
        if not roll_no:
            raise ValueError("roll_no is required")
        user = self.model(roll_no=roll_no.strip(), name=name.strip(), **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, roll_no: str, name: str, password: str, **extra_fields):
        extra_fields.setdefault("role", User.Role.ADMIN)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("must_change_password", False)
        return self.create_user(roll_no=roll_no, name=name, password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        VOLUNTEER = "volunteer", "Volunteer"
        GROUP_LEADER = "group_leader", "Group Leader"
        OFFICER = "officer", "Programme Officer"
        ADMIN = "admin", "Admin"

    name = models.CharField(max_length=150)
    roll_no = models.CharField(max_length=64, unique=True)
    phone = models.CharField(max_length=20, blank=True, default="")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.VOLUNTEER)
    must_change_password = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = "roll_no"
    REQUIRED_FIELDS = ["name"]

    class Meta:
        db_table = "user"

    def __str__(self) -> str:
        return f"{self.roll_no} - {self.name} ({self.role})"
