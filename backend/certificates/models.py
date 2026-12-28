import secrets
from django.conf import settings
from django.db import models
from camps.models import Camp


def generate_certificate_code() -> str:
    return f"NSS-{secrets.token_hex(4).upper()}"


class Certificate(models.Model):
    camp = models.ForeignKey(Camp, on_delete=models.CASCADE, related_name="certificates")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="certificates",
    )
    code = models.CharField(max_length=32, unique=True, default=generate_certificate_code)
    hours = models.PositiveIntegerField(default=0)
    issued_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "certificate"
        constraints = [
            models.UniqueConstraint(fields=["camp", "user"], name="unique_certificate_camp_user")
        ]

    @property
    def is_valid(self) -> bool:
        return self.revoked_at is None

    def __str__(self) -> str:
        return f"{self.code} ({self.user.roll_no})"
