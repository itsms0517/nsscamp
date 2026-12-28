import uuid
from django.conf import settings
from django.db import models
from camps.models import Session


class Attendance(models.Model):
    class Method(models.TextChoices):
        QR = "qr", "QR Scan"
        MANUAL = "manual", "Manual"

    class Status(models.TextChoices):
        SYNCED = "synced", "Synced"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="attendance_records")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )
    scanned_at = models.DateTimeField()
    synced_at = models.DateTimeField(auto_now_add=True)
    method = models.CharField(max_length=16, choices=Method.choices, default=Method.QR)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SYNCED)
    client_uuid = models.UUIDField(default=uuid.uuid4, unique=True)
    note = models.TextField(blank=True, default="")

    class Meta:
        db_table = "attendance"
        constraints = [
            models.UniqueConstraint(fields=["session", "user"], name="unique_attendance_session_user")
        ]

    def __str__(self) -> str:
        return f"{self.user.roll_no} @ {self.session.title} ({self.status})"
