from django.conf import settings
from django.db import models
from camps.models import Group, Session


class Activity(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="activities")
    group = models.ForeignKey(
        Group,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activities",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="activities",
    )
    note = models.TextField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "activity"
        indexes = [models.Index(fields=["session"], name="idx_activity_session")]

    def __str__(self) -> str:
        return f"Activity by {self.author.roll_no} ({self.status})"


class ActivityPhoto(models.Model):
    activity = models.ForeignKey(Activity, on_delete=models.CASCADE, related_name="photos")
    file_key = models.CharField(max_length=500)
    content_type = models.CharField(max_length=100, default="image/jpeg")
    size = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "activity_photo"

    def __str__(self) -> str:
        return self.file_key
