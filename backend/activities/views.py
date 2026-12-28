import os
import uuid
import boto3
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from activities.models import Activity, ActivityPhoto
from camps.models import Camp, CampMember, Session


ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB


class ActivityPhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = ActivityPhoto
        fields = ["id", "file_key", "content_type", "size"]


class ActivitySerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.name", read_only=True)
    session_title = serializers.CharField(source="session.title", read_only=True)
    photos = ActivityPhotoSerializer(many=True, read_only=True)

    class Meta:
        model = Activity
        fields = [
            "id",
            "session",
            "session_title",
            "group",
            "author",
            "author_name",
            "note",
            "status",
            "created_at",
            "photos",
        ]
        read_only_fields = ["id", "author", "status", "created_at"]


class CreateActivitySerializer(serializers.Serializer):
    session_id = serializers.IntegerField()
    note = serializers.CharField(min_length=2)
    photos = serializers.ListField(
        child=serializers.DictField(), required=False, default=list
    )


class PresignUploadSerializer(serializers.Serializer):
    filename = serializers.CharField(max_length=150)
    content_type = serializers.ChoiceField(choices=list(ALLOWED_IMAGE_TYPES))
    size = serializers.IntegerField(min_value=1, max_value=MAX_IMAGE_BYTES)


class PresignUploadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PresignUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ext = os.path.splitext(serializer.validated_data["filename"])[1].lower() or ".jpg"
        file_key = f"activities/{request.user.id}/{uuid.uuid4().hex}{ext}"

        bucket = os.getenv("S3_BUCKET_NAME")
        endpoint = os.getenv("S3_ENDPOINT_URL")
        if bucket and os.getenv("S3_ACCESS_KEY_ID"):
            client = boto3.client(
                "s3",
                endpoint_url=endpoint or None,
                aws_access_key_id=os.getenv("S3_ACCESS_KEY_ID"),
                aws_secret_access_key=os.getenv("S3_SECRET_ACCESS_KEY"),
            )
            upload_url = client.generate_presigned_url(
                "put_object",
                Params={
                    "Bucket": bucket,
                    "Key": file_key,
                    "ContentType": serializer.validated_data["content_type"],
                },
                ExpiresIn=300,
            )
        else:
            upload_url = None

        return Response({"file_key": file_key, "upload_url": upload_url})


class ActivityListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        camp_id = request.query_params.get("camp_id")
        qs = Activity.objects.select_related("author", "session", "group").prefetch_related("photos")
        if camp_id:
            camp = get_object_or_404(Camp, pk=camp_id)
            if (
                request.user.role != User.Role.ADMIN
                and camp.officer_id != request.user.id
                and not CampMember.objects.filter(camp=camp, user=request.user).exists()
            ):
                return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)
            qs = qs.filter(session__camp=camp)
        else:
            qs = qs.filter(author=request.user)
        return Response(ActivitySerializer(qs.order_by("-created_at"), many=True).data)

    def post(self, request):
        serializer = CreateActivitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = get_object_or_404(Session.objects.select_related("camp"), pk=serializer.validated_data["session_id"])
        membership = CampMember.objects.filter(camp=session.camp, user=request.user).first()
        if membership is None and session.camp.officer_id != request.user.id:
            return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)

        activity = Activity.objects.create(
            session=session,
            group=membership.group if membership else None,
            author=request.user,
            note=serializer.validated_data["note"],
        )
        for photo in serializer.validated_data["photos"]:
            content_type = photo.get("content_type", "image/jpeg")
            size = int(photo.get("size", 0))
            if content_type in ALLOWED_IMAGE_TYPES and 0 < size <= MAX_IMAGE_BYTES:
                ActivityPhoto.objects.create(
                    activity=activity,
                    file_key=str(photo["file_key"]),
                    content_type=content_type,
                    size=size,
                )
        return Response(ActivitySerializer(activity).data, status=status.HTTP_201_CREATED)
