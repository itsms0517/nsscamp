from django.urls import path
from reports.views import AttendanceReportExportView

urlpatterns = [
    path("camps/<int:camp_id>/reports/attendance", AttendanceReportExportView.as_view(), name="report-attendance"),
]
