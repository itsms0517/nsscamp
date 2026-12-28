from rest_framework import serializers
from attendance.models import Attendance


class AttendanceSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.name", read_only=True)
    roll_no = serializers.CharField(source="user.roll_no", read_only=True)
    session_title = serializers.CharField(source="session.title", read_only=True)

    class Meta:
        model = Attendance
        fields = [
            "id",
            "session",
            "session_title",
            "user",
            "user_name",
            "roll_no",
            "scanned_at",
            "synced_at",
            "method",
            "status",
            "client_uuid",
            "note",
        ]
        read_only_fields = fields


class ScanItemSerializer(serializers.Serializer):
    session_id = serializers.IntegerField()
    code = serializers.CharField(max_length=64)
    scanned_at = serializers.DateTimeField()
    client_uuid = serializers.UUIDField()


class AttendanceSyncSerializer(serializers.Serializer):
    scans = ScanItemSerializer(many=True)


class AttendancePatchSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Attendance.Status.choices)
    note = serializers.CharField(required=False, allow_blank=True, default="")


class ManualAttendanceSerializer(serializers.Serializer):
    session_id = serializers.IntegerField()
    user_id = serializers.IntegerField()
    status = serializers.ChoiceField(
        choices=[Attendance.Status.APPROVED, Attendance.Status.REJECTED],
        default=Attendance.Status.APPROVED,
    )
    note = serializers.CharField(min_length=2)
