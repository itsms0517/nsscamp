from django.urls import path
from activities.views import ActivityListCreateView, PresignUploadView

urlpatterns = [
    path("activities", ActivityListCreateView.as_view(), name="activities"),
    path("uploads/presign", PresignUploadView.as_view(), name="uploads-presign"),
]
