# File: urls.py
# Author: Alen Denny (adenny@bu.edu)
# Description: Root URLs. "/" is a tiny health check (also handy for waking the server).

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health(request):
    return JsonResponse({"status": "ok", "service": "garage-log-api"})


urlpatterns = [
    path("", health),
    path("admin/", admin.site.urls),
    path("project/", include("project.urls")),  # web app at /project/, API at /project/api/
]

if settings.DEBUG and not settings.USE_CLOUDINARY:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
