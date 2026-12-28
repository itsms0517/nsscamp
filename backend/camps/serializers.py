from rest_framework import serializers
from camps.models import Camp, CampMember, Group, Session


class GroupSerializer(serializers.ModelSerializer):
    leader_name = serializers.CharField(source="leader.name", read_only=True, default=None)

    class Meta:
        model = Group
        fields = ["id", "camp", "name", "leader", "leader_name"]
        read_only_fields = ["id", "camp"]


class CampSerializer(serializers.ModelSerializer):
    officer_name = serializers.CharField(source="officer.name", read_only=True)
    groups = GroupSerializer(many=True, read_only=True)

    class Meta:
        model = Camp
        fields = [
            "id",
            "name",
            "village",
            "start_date",
            "end_date",
            "status",
            "officer",
            "officer_name",
            "groups",
        ]
        read_only_fields = ["id", "officer", "officer_name"]

    def validate(self, attrs):
        start = attrs.get("start_date")
        end = attrs.get("end_date")
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": "end_date cannot be before start_date."})
        return attrs


class CampMemberSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="user.name", read_only=True)
    roll_no = serializers.CharField(source="user.roll_no", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)
    role = serializers.CharField(source="user.role", read_only=True)
    group_name = serializers.CharField(source="group.name", read_only=True, default=None)

    class Meta:
        model = CampMember
        fields = ["id", "user", "name", "roll_no", "phone", "role", "group", "group_name", "photo_consent"]


class SessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Session
        fields = ["id", "camp", "title", "starts_at", "ends_at"]
        read_only_fields = ["id", "camp"]

    def validate(self, attrs):
        starts = attrs.get("starts_at")
        ends = attrs.get("ends_at")
        if starts and ends and ends <= starts:
            raise serializers.ValidationError({"ends_at": "ends_at must be after starts_at."})
        return attrs


class OfficerSessionSerializer(SessionSerializer):
    class Meta(SessionSerializer.Meta):
        fields = SessionSerializer.Meta.fields + ["qr_secret"]
