from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, HttpResponseNotFound, JsonResponse
from django.urls import include, path, re_path


def health_check(_request):
    return JsonResponse({"status": "ok"})


def spa_index(_request):
    index_path = settings.BASE_DIR.parent / "frontend" / "dist" / "index.html"
    if index_path.exists():
        return FileResponse(open(index_path, "rb"), content_type="text/html")
    return HttpResponseNotFound("Frontend build not found. Run npm run build in frontend/.")


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/health", health_check, name="health-check"),
    path("api/v1/", include("accounts.urls")),
    path("api/v1/", include("camps.urls")),
    path("api/v1/", include("attendance.urls")),
    path("api/v1/", include("activities.urls")),
    path("api/v1/", include("certificates.urls")),
    path("api/v1/", include("reports.urls")),
    re_path(r"^(?!api/|admin/|static/|media/).*$", spa_index, name="spa-index"),
]
