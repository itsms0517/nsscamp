import secrets
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


def generate_qr_secret() -> str:
    return secrets.token_hex(32)


class Camp(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"

    name = models.CharField(max_length=200)
    village = models.CharField(max_length=200)
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    officer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="managed_camps",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "camp"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gte=models.F("start_date")),
                name="camp_end_date_gte_start_date",
            )
        ]

    def clean(self):
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValidationError("end_date cannot be before start_date.")

    def __str__(self) -> str:
        return f"{self.name} ({self.village})"


class Group(models.Model):
    camp = models.ForeignKey(Camp, on_delete=models.CASCADE, related_name="groups")
    name = models.CharField(max_length=100)
    leader = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="led_groups",
    )

    class Meta:
        db_table = "group"
        constraints = [
            models.UniqueConstraint(fields=["camp", "name"], name="unique_group_name_per_camp")
        ]

    def __str__(self) -> str:
        return f"{self.camp.name} - {self.name}"


class CampMember(models.Model):
    camp = models.ForeignKey(Camp, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="camp_memberships",
    )
    group = models.ForeignKey(
        Group,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="members",
    )
    photo_consent = models.BooleanField(default=False)

    class Meta:
        db_table = "camp_member"
        constraints = [
            models.UniqueConstraint(fields=["camp", "user"], name="unique_user_per_camp")
        ]

    def __str__(self) -> str:
        return f"{self.user.roll_no} in {self.camp.name}"


class Session(models.Model):
    camp = models.ForeignKey(Camp, on_delete=models.CASCADE, related_name="sessions")
    title = models.CharField(max_length=200)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    qr_secret = models.CharField(max_length=64, default=generate_qr_secret)

    class Meta:
        db_table = "session"
        indexes = [
            models.Index(fields=["camp", "starts_at"], name="idx_session_camp_starts_at")
        ]
        ordering = ["starts_at"]

    def clean(self):
        if self.ends_at and self.starts_at and self.ends_at <= self.starts_at:
            raise ValidationError("ends_at must be after starts_at.")

    def __str__(self) -> str:
        return f"{self.camp.name}: {self.title}"
