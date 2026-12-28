import os
from django.core.management.base import BaseCommand
from accounts.models import User


class Command(BaseCommand):
    help = "Create initial admin/officer user from ADMIN_ROLL_NO, ADMIN_NAME, ADMIN_PASSWORD env vars if missing."

    def handle(self, *args, **options):
        roll_no = os.getenv("ADMIN_ROLL_NO", "").strip()
        name = os.getenv("ADMIN_NAME", "Admin").strip()
        password = os.getenv("ADMIN_PASSWORD", "").strip()

        if not roll_no or not password:
            self.stdout.write("ADMIN_ROLL_NO or ADMIN_PASSWORD not set; skipping ensure_admin.")
            return

        if User.objects.filter(roll_no=roll_no).exists():
            self.stdout.write(f"User {roll_no} already exists.")
            return

        User.objects.create_superuser(roll_no=roll_no, name=name, password=password)
        self.stdout.write(f"Created superuser {roll_no} ({name}).")
