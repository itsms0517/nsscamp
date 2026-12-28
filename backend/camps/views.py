import csv
import io
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsOfficerOrAdmin
from camps.models import Camp, CampMember, Group, Session
from camps.serializers import (
    CampMemberSerializer,
    CampSerializer,
    OfficerSessionSerializer,
    SessionSerializer,
)


def _user_can_access_camp(user: User, camp: Camp) -> bool:
    if user.role == User.Role.ADMIN or camp.officer_id == user.id:
        return True
    return CampMember.objects.filter(camp=camp, user=user).exists()


def _user_can_manage_camp(user: User, camp: Camp) -> bool:
    return user.role == User.Role.ADMIN or (
        user.role == User.Role.OFFICER and camp.officer_id == user.id
    )


class CampListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsOfficerOrAdmin()]
        return [IsAuthenticated()]

    def get(self, request):
        user = request.user
        if user.role == User.Role.ADMIN:
            camps = Camp.objects.all()
        elif user.role == User.Role.OFFICER:
            camps = Camp.objects.filter(officer=user)
        else:
            camps = Camp.objects.filter(members__user=user).distinct()
        return Response(CampSerializer(camps.order_by("-start_date"), many=True).data)

    def post(self, request):
        serializer = CampSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        camp = serializer.save(officer=request.user)
        return Response(CampSerializer(camp).data, status=status.HTTP_201_CREATED)


class CampMembersImportView(APIView):
    permission_classes = [IsOfficerOrAdmin]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, camp_id: int):
        camp = get_object_or_404(Camp, pk=camp_id)
        if not _user_can_manage_camp(request.user, camp):
            return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)

        csv_file = request.FILES.get("file")
        if csv_file is not None:
            raw_text = csv_file.read().decode("utf-8-sig")
        elif isinstance(request.data.get("csv"), str):
            raw_text = request.data["csv"]
        else:
            return Response(
                {"detail": "Provide a CSV file in 'file' or raw text in 'csv'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        reader = csv.DictReader(io.StringIO(raw_text))
        created_count = 0
        updated_count = 0
        errors = []

        with transaction.atomic():
            for idx, row in enumerate(reader, start=2):
                roll_no = (row.get("roll_no") or "").strip()
                name = (row.get("name") or "").strip()
                if not roll_no or not name:
                    errors.append({"row": idx, "error": "roll_no and name are required."})
                    continue

                phone = (row.get("phone") or "").strip()
                group_name = (row.get("group") or "").strip()
                role = (row.get("role") or User.Role.VOLUNTEER).strip().lower()
                if role not in (User.Role.VOLUNTEER, User.Role.GROUP_LEADER):
                    role = User.Role.VOLUNTEER
                photo_consent = (row.get("photo_consent") or "").strip().lower() in (
                    "1",
                    "true",
                    "yes",
                )
                initial_password = (row.get("password") or roll_no).strip()

                user, user_created = User.objects.get_or_create(
                    roll_no=roll_no,
                    defaults={
                        "name": name,
                        "phone": phone,
                        "role": role,
                        "must_change_password": True,
                    },
                )
                if user_created:
                    user.set_password(initial_password)
                    user.save(update_fields=["password"])
                    created_count += 1
                else:
                    user.name = name
                    if phone:
                        user.phone = phone
                    if user.role in (User.Role.VOLUNTEER, User.Role.GROUP_LEADER):
                        user.role = role
                    user.save(update_fields=["name", "phone", "role"])
                    updated_count += 1

                group = None
                if group_name:
                    group, _ = Group.objects.get_or_create(camp=camp, name=group_name)
                    if role == User.Role.GROUP_LEADER and group.leader_id is None:
                        group.leader = user
                        group.save(update_fields=["leader"])

                CampMember.objects.update_or_create(
                    camp=camp,
                    user=user,
                    defaults={"group": group, "photo_consent": photo_consent},
                )

        return Response(
            {
                "created": created_count,
                "updated": updated_count,
                "errors": errors,
            },
            status=status.HTTP_200_OK,
        )


class CampMemberListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, camp_id: int):
        camp = get_object_or_404(Camp, pk=camp_id)
        if not _user_can_manage_camp(request.user, camp) and request.user.role != User.Role.GROUP_LEADER:
            return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)
        members = CampMember.objects.filter(camp=camp).select_related("user", "group").order_by("user__roll_no")
        return Response(CampMemberSerializer(members, many=True).data)


class CampSessionsView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsOfficerOrAdmin()]
        return [IsAuthenticated()]

    def get(self, request, camp_id: int):
        camp = get_object_or_404(Camp, pk=camp_id)
        if not _user_can_access_camp(request.user, camp):
            return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)
        sessions = Session.objects.filter(camp=camp).order_by("starts_at")
        serializer_cls = (
            OfficerSessionSerializer if _user_can_manage_camp(request.user, camp) else SessionSerializer
        )
        return Response(serializer_cls(sessions, many=True).data)

    def post(self, request, camp_id: int):
        camp = get_object_or_404(Camp, pk=camp_id)
        if not _user_can_manage_camp(request.user, camp):
            return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)
        serializer = OfficerSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = serializer.save(camp=camp)
        return Response(OfficerSessionSerializer(session).data, status=status.HTTP_201_CREATED)
