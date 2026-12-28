from django.core import signing
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from accounts.models import User

_SIGNER = signing.TimestampSigner(salt="nss-camp-trail-auth")
TOKEN_MAX_AGE_SECONDS = 14 * 24 * 3600  # 14 days


def make_auth_token(user: User) -> str:
    return _SIGNER.sign(str(user.pk))


class SignedBearerAuthentication(BaseAuthentication):
    keyword = "Bearer"

    def authenticate(self, request):
        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth_header.startswith(f"{self.keyword} "):
            return None
        token = auth_header[len(self.keyword) + 1 :].strip()
        if not token:
            return None
        try:
            user_id = _SIGNER.unsign(token, max_age=TOKEN_MAX_AGE_SECONDS)
            user = User.objects.get(pk=int(user_id), is_active=True)
        except (signing.BadSignature, signing.SignatureExpired, User.DoesNotExist, ValueError):
            raise AuthenticationFailed("Invalid or expired auth token.")
        return (user, token)
