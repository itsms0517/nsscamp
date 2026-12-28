from django.urls import path
from attendance.views import (
    AttendancePatchView,
    AttendanceSyncView,
    CampAttendanceListView,
    ManualAttendanceView,
)

urlpatterns = [
    path("attendance/sync", AttendanceSyncView.as_view(), name="attendance-sync"),
    path("attendance/manual", ManualAttendanceView.as_view(), name="attendance-manual"),
    path("attendance/<int:attendance_id>", AttendancePatchView.as_view(), name="attendance-patch"),
    path("camps/<int:camp_id>/attendance", CampAttendanceListView.as_view(), name="camp-attendance-list"),
]
