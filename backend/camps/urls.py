from django.urls import path
from camps.views import (
    CampListCreateView,
    CampMemberListView,
    CampMembersImportView,
    CampSessionsView,
)

urlpatterns = [
    path("camps", CampListCreateView.as_view(), name="camp-list-create"),
    path("camps/<int:camp_id>/members/import", CampMembersImportView.as_view(), name="camp-members-import"),
    path("camps/<int:camp_id>/members", CampMemberListView.as_view(), name="camp-members"),
    path("camps/<int:camp_id>/sessions", CampSessionsView.as_view(), name="camp-sessions"),
]
