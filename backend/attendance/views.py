from django.db import IntegrityError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsOfficerOrAdmin
from attendance.models import Attendance
from attendance.qr import verify_qr_code
from attendance.serializers import (
    AttendancePatchSerializer,
    AttendanceSerializer,
    AttendanceSyncSerializer,
    ManualAttendanceSerializer,
)
from audit.models import AuditLog
from camps.models import Camp, CampMember, Session


class AttendanceSyncView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AttendanceSyncSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        results = []
        for item in serializer.validated_data["scans"]:
            client_uuid = item["client_uuid"]
            session_id = item["session_id"]
            scanned_at = item["scanned_at"]
            code = item["code"]

            # Idempotency check by client_uuid
            existing = Attendance.objects.filter(client_uuid=client_uuid, user=request.user).first()
            if existing is not None:
                results.append(
                    {
                        "client_uuid": str(client_uuid),
                        "status": "duplicate",
                        "record": AttendanceSerializer(existing).data,
                    }
                )
                continue

            session = Session.objects.select_related("camp").filter(pk=session_id).first()
            if session is None:
                results.append(
                    {
                        "client_uuid": str(client_uuid),
                        "status": "error",
                        "error": "Session not found.",
                    }
                )
                continue

            if not CampMember.objects.filter(camp=session.camp, user=request.user).exists():
                results.append(
                    {
                        "client_uuid": str(client_uuid),
                        "status": "error",
                        "error": "User is not a member of this camp.",
                    }
                )
                continue

            if not (session.starts_at <= scanned_at <= session.ends_at):
                results.append(
                    {
                        "client_uuid": str(client_uuid),
                        "status": "error",
                        "error": "Scan time is outside session hours.",
                    }
                )
                continue

            if not verify_qr_code(session.qr_secret, session.id, code, scanned_at):
                results.append(
                    {
                        "client_uuid": str(client_uuid),
                        "status": "error",
                        "error": "Invalid or expired QR code.",
                    }
                )
                continue

            existing_session_record = Attendance.objects.filter(
                session=session, user=request.user
            ).first()
            if existing_session_record is not None:
                results.append(
                    {
                        "client_uuid": str(client_uuid),
                        "status": "duplicate",
                        "record": AttendanceSerializer(existing_session_record).data,
                    }
                )
                continue

            try:
                record = Attendance.objects.create(
                    session=session,
                    user=request.user,
                    scanned_at=scanned_at,
                    method=Attendance.Method.QR,
                    status=Attendance.Status.SYNCED,
                    client_uuid=client_uuid,
                )
            except IntegrityError:
                record = Attendance.objects.get(session=session, user=request.user)
                results.append(
                    {
                        "client_uuid": str(client_uuid),
                        "status": "duplicate",
                        "record": AttendanceSerializer(record).data,
                    }
                )
                continue

            results.append(
                {
                    "client_uuid": str(client_uuid),
                    "status": "created",
                    "record": AttendanceSerializer(record).data,
                }
            )

        return Response({"results": results}, status=status.HTTP_200_OK)


class AttendancePatchView(APIView):
    permission_classes = [IsOfficerOrAdmin]

    def patch(self, request, attendance_id: int):
        record = get_object_or_404(Attendance.objects.select_related("session__camp"), pk=attendance_id)
        if (
            request.user.role != User.Role.ADMIN
            and record.session.camp.officer_id != request.user.id
        ):
            return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)

        serializer = AttendancePatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        before = {"status": record.status, "note": record.note}
        record.status = serializer.validated_data["status"]
        if "note" in serializer.validated_data:
            record.note = serializer.validated_data["note"]
        record.save(update_fields=["status", "note"])
        after = {"status": record.status, "note": record.note}

        AuditLog.objects.create(
            actor=request.user,
            action="attendance.patch",
            target=f"attendance:{record.id}",
            before=before,
            after=after,
        )
        return Response(AttendanceSerializer(record).data)


class ManualAttendanceView(APIView):
    permission_classes = [IsOfficerOrAdmin]

    def post(self, request):
        serializer = ManualAttendanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = get_object_or_404(Session.objects.select_related("camp"), pk=serializer.validated_data["session_id"])
        if (
            request.user.role != User.Role.ADMIN
            and session.camp.officer_id != request.user.id
        ):
            return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)

        student = get_object_or_404(User, pk=serializer.validated_data["user_id"])
        if not CampMember.objects.filter(camp=session.camp, user=student).exists():
            return Response(
                {"detail": "Student is not a member of this camp."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        existing = Attendance.objects.filter(session=session, user=student).first()
        before = (
            {"status": existing.status, "method": existing.method, "note": existing.note}
            if existing
            else None
        )
        now = timezone.now()
        if existing:
            existing.status = serializer.validated_data["status"]
            existing.method = Attendance.Method.MANUAL
            existing.note = serializer.validated_data["note"]
            existing.save(update_fields=["status", "method", "note"])
            record = existing
        else:
            record = Attendance.objects.create(
                session=session,
                user=student,
                scanned_at=now,
                method=Attendance.Method.MANUAL,
                status=serializer.validated_data["status"],
                note=serializer.validated_data["note"],
            )

        AuditLog.objects.create(
            actor=request.user,
            action="attendance.manual",
            target=f"attendance:{record.id}",
            before=before,
            after={"status": record.status, "method": record.method, "note": record.note},
        )
        return Response(AttendanceSerializer(record).data, status=status.HTTP_201_CREATED)


class CampAttendanceListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, camp_id: int):
        camp = get_object_or_404(Camp, pk=camp_id)
        qs = Attendance.objects.filter(session__camp=camp).select_related("user", "session")

        is_manager = request.user.role == User.Role.ADMIN or camp.officer_id == request.user.id
        if not is_manager:
            if not CampMember.objects.filter(camp=camp, user=request.user).exists():
                return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)
            qs = qs.filter(user=request.user)

        session_id = request.query_params.get("session_id")
        if session_id:
            qs = qs.filter(session_id=session_id)
        status_filter = request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)

        return Response(AttendanceSerializer(qs.order_by("-scanned_at"), many=True).data)
