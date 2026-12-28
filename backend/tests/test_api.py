import io
import uuid
from datetime import timedelta
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from attendance.models import Attendance
from attendance.qr import compute_qr_code
from audit.models import AuditLog
from camps.models import Camp, CampMember, Session


class NSSCampTrailAPITests(APITestCase):
    def setUp(self):
        self.officer = User.objects.create_user(
            roll_no="OFF001",
            name="Prof. Sharma",
            password="officerpass",
            role=User.Role.OFFICER,
            must_change_password=False,
        )
        self.volunteer = User.objects.create_user(
            roll_no="NSS101",
            name="Aarav Patil",
            password="volpass",
            role=User.Role.VOLUNTEER,
            must_change_password=True,
        )
        self.outsider = User.objects.create_user(
            roll_no="NSS999",
            name="Outsider Student",
            password="outpass",
            role=User.Role.VOLUNTEER,
            must_change_password=False,
        )

        today = timezone.now().date()
        self.camp = Camp.objects.create(
            name="Winter Village Camp 2026",
            village="Shirgaon",
            start_date=today,
            end_date=today + timedelta(days=6),
            officer=self.officer,
        )
        CampMember.objects.create(camp=self.camp, user=self.volunteer, photo_consent=True)

        now = timezone.now()
        self.session = Session.objects.create(
            camp=self.camp,
            title="Morning Shramdaan",
            starts_at=now - timedelta(hours=1),
            ends_at=now + timedelta(hours=2),
        )

    def test_login_and_forced_password_change(self):
        res = self.client.post("/api/v1/auth/login", {"roll_no": "NSS101", "password": "volpass"})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data["must_change_password"])

        res2 = self.client.post(
            "/api/v1/auth/change-password",
            {"current_password": "volpass", "new_password": "newvolpass123"},
        )
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertFalse(res2.data["must_change_password"])

    def test_volunteer_cannot_create_camp_or_see_qr_secret(self):
        self.client.force_authenticate(user=self.volunteer)
        res = self.client.post(
            "/api/v1/camps",
            {
                "name": "Unauthorized Camp",
                "village": "Test",
                "start_date": "2026-12-28",
                "end_date": "2026-12-30",
            },
        )
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        sessions_res = self.client.get(f"/api/v1/camps/{self.camp.id}/sessions")
        self.assertEqual(sessions_res.status_code, status.HTTP_200_OK)
        self.assertNotIn("qr_secret", sessions_res.data[0])

    def test_offline_qr_sync_idempotency_and_partial_failures(self):
        self.client.force_authenticate(user=self.volunteer)
        scan_time = timezone.now()
        valid_code = compute_qr_code(self.session.qr_secret, self.session.id, scan_time.timestamp())
        valid_uuid = str(uuid.uuid4())
        bad_uuid = str(uuid.uuid4())

        payload = {
            "scans": [
                {
                    "session_id": self.session.id,
                    "code": valid_code,
                    "scanned_at": scan_time.isoformat(),
                    "client_uuid": valid_uuid,
                },
                {
                    "session_id": self.session.id,
                    "code": "WRONGCODE123",
                    "scanned_at": scan_time.isoformat(),
                    "client_uuid": bad_uuid,
                },
            ]
        }
        res = self.client.post("/api/v1/attendance/sync", payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["results"][0]["status"], "created")
        self.assertEqual(res.data["results"][1]["status"], "error")

        # Re-sending same client_uuid returns duplicate without error
        res_dup = self.client.post("/api/v1/attendance/sync", {"scans": [payload["scans"][0]]}, format="json")
        self.assertEqual(res_dup.status_code, status.HTTP_200_OK)
        self.assertEqual(res_dup.data["results"][0]["status"], "duplicate")

    def test_outsider_cannot_sync_attendance(self):
        self.client.force_authenticate(user=self.outsider)
        scan_time = timezone.now()
        valid_code = compute_qr_code(self.session.qr_secret, self.session.id, scan_time.timestamp())
        res = self.client.post(
            "/api/v1/attendance/sync",
            {
                "scans": [
                    {
                        "session_id": self.session.id,
                        "code": valid_code,
                        "scanned_at": scan_time.isoformat(),
                        "client_uuid": str(uuid.uuid4()),
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["results"][0]["status"], "error")

    def test_officer_csv_import_approval_audit_export_and_certificate_verify(self):
        self.client.force_authenticate(user=self.officer)

        csv_data = "roll_no,name,phone,group,role,photo_consent\nNSS102,Meera Joshi,9876543210,Group A,volunteer,yes\n"
        import_res = self.client.post(
            f"/api/v1/camps/{self.camp.id}/members/import",
            {"csv": csv_data},
            format="json",
        )
        self.assertEqual(import_res.status_code, status.HTTP_200_OK)
        self.assertEqual(import_res.data["created"], 1)

        # Manual attendance creates AuditLog
        manual_res = self.client.post(
            "/api/v1/attendance/manual",
            {
                "session_id": self.session.id,
                "user_id": self.volunteer.id,
                "status": "approved",
                "note": "Phone battery died at camp site",
            },
            format="json",
        )
        self.assertEqual(manual_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(AuditLog.objects.count(), 1)

        # Export CSV and XLSX
        csv_export = self.client.get(f"/api/v1/camps/{self.camp.id}/reports/attendance?format=csv")
        self.assertEqual(csv_export.status_code, status.HTTP_200_OK)
        self.assertIn("NSS101", csv_export.content.decode("utf-8"))

        xlsx_export = self.client.get(f"/api/v1/camps/{self.camp.id}/reports/attendance?format=xlsx")
        self.assertEqual(xlsx_export.status_code, status.HTTP_200_OK)

        # Issue certificates and verify publicly
        cert_res = self.client.post(
            f"/api/v1/camps/{self.camp.id}/certificates",
            {"min_attendance_percent": 50},
            format="json",
        )
        self.assertEqual(cert_res.status_code, status.HTTP_200_OK)
        self.assertEqual(cert_res.data["issued_count"], 1)
        code = cert_res.data["certificates"][0]["code"]

        self.client.force_authenticate(user=None)
        verify_res = self.client.get(f"/api/v1/verify/{code}")
        self.assertEqual(verify_res.status_code, status.HTTP_200_OK)
        self.assertTrue(verify_res.data["valid"])
        self.assertEqual(verify_res.data["name"], "Aarav Patil")
        self.assertNotIn("roll_no", verify_res.data)
