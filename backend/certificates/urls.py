from django.urls import path
from certificates.views import IssueCertificatesView, VerifyCertificateView

urlpatterns = [
    path("camps/<int:camp_id>/certificates", IssueCertificatesView.as_view(), name="camp-certificates"),
    path("verify/<str:code>", VerifyCertificateView.as_view(), name="verify-certificate"),
]
