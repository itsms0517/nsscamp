import csv
import io
from zoneinfo import ZoneInfo
import openpyxl
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsOfficerOrAdmin
from attendance.models import Attendance
from camps.models import Camp

IST = ZoneInfo("Asia/Kolkata")


class AttendanceReportExportView(APIView):
    permission_classes = [IsOfficerOrAdmin]

    def get(self, request, camp_id: int):
        camp = get_object_or_404(Camp, pk=camp_id)
        if request.user.role != User.Role.ADMIN and camp.officer_id != request.user.id:
            return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)

        fmt = request.query_params.get("format", "csv").lower()
        records = (
            Attendance.objects.filter(session__camp=camp)
            .select_related("user", "session")
            .order_by("session__starts_at", "user__roll_no")
        )

        headers = ["Roll No", "Student Name", "Session", "Scanned At (IST)", "Method", "Status", "Note"]
        rows = [
            [
                r.user.roll_no,
                r.user.name,
                r.session.title,
                r.scanned_at.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S"),
                r.method,
                r.status,
                r.note,
            ]
            for r in records
        ]

        if fmt == "xlsx":
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Attendance"
            ws.append(headers)
            for row in rows:
                ws.append(row)
            buf = io.BytesIO()
            wb.save(buf)
            buf.seek(0)
            response = HttpResponse(
                buf.getvalue(),
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            response["Content-Disposition"] = f'attachment; filename="camp-{camp.id}-attendance.xlsx"'
            return response

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(headers)
        writer.writerows(rows)
        response = HttpResponse(output.getvalue(), content_type="text/csv")
        response["Content-Disposition"] = f'attachment; filename="camp-{camp.id}-attendance.csv"'
        return response
