import math
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsOfficerOrAdmin
from attendance.models import Attendance
from camps.models import Camp, CampMember, Session
from certificates.models import Certificate


class VerifyRateThrottle(SimpleRateThrottle):
    scope = "verify"

    def get_cache_key(self, request, view):
        return self.get_ident(request)


class CertificateSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.name", read_only=True)
    roll_no = serializers.CharField(source="user.roll_no", read_only=True)
    camp_name = serializers.CharField(source="camp.name", read_only=True)
    valid = serializers.BooleanField(source="is_valid", read_only=True)

    class Meta:
        model = Certificate
        fields = [
            "id",
            "camp",
            "camp_name",
            "user",
            "user_name",
            "roll_no",
            "code",
            "hours",
            "issued_at",
            "revoked_at",
            "valid",
        ]


class IssueCertificatesView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsOfficerOrAdmin()]
        return [IsAuthenticated()]

    def get(self, request, camp_id: int):
        camp = get_object_or_404(Camp, pk=camp_id)
        qs = Certificate.objects.filter(camp=camp).select_related("user", "camp")
        if request.user.role != User.Role.ADMIN and camp.officer_id != request.user.id:
            qs = qs.filter(user=request.user)
        return Response(CertificateSerializer(qs, many=True).data)

    def post(self, request, camp_id: int):
        camp = get_object_or_404(Camp, pk=camp_id)
        if request.user.role != User.Role.ADMIN and camp.officer_id != request.user.id:
            return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)

        min_percent = float(request.data.get("min_attendance_percent", 75))
        sessions = list(Session.objects.filter(camp=camp))
        total_sessions = len(sessions)
        if total_sessions == 0:
            return Response(
                {"detail": "Cannot issue certificates for a camp with no sessions."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        session_hours = {
            s.id: max(1, math.ceil((s.ends_at - s.starts_at).total_seconds() / 3600))
            for s in sessions
        }

        members = CampMember.objects.filter(camp=camp).select_related("user")
        issued = []
        for member in members:
            approved = Attendance.objects.filter(
                session__camp=camp,
                user=member.user,
            ).filter(Q(status=Attendance.Status.APPROVED) | Q(status=Attendance.Status.SYNCED))
            attended_count = approved.count()
            pct = (attended_count / total_sessions) * 100.0
            if pct < min_percent:
                continue
            total_hours = sum(session_hours.get(a.session_id, 1) for a in approved)
            cert, _ = Certificate.objects.get_or_create(
                camp=camp,
                user=member.user,
                defaults={"hours": total_hours},
            )
            if cert.hours != total_hours:
                cert.hours = total_hours
                cert.save(update_fields=["hours"])
            issued.append(cert)

        return Response(
            {"issued_count": len(issued), "certificates": CertificateSerializer(issued, many=True).data},
            status=status.HTTP_200_OK,
        )


class VerifyCertificateView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [VerifyRateThrottle]

    def get(self, request, code: str):
        cert = Certificate.objects.select_related("camp", "user").filter(code=code.strip().upper()).first()
        if cert is None:
            return Response({"valid": False, "detail": "Certificate not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(
            {
                "valid": cert.is_valid,
                "code": cert.code,
                "name": cert.user.name,
                "camp": cert.camp.name,
                "village": cert.camp.village,
                "start_date": cert.camp.start_date,
                "end_date": cert.camp.end_date,
                "hours": cert.hours,
                "issued_at": cert.issued_at,
                "revoked_at": cert.revoked_at,
            }
        )
