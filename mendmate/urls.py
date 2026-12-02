from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path("admin/", admin.site.urls),
    # Uploaded profile photos. Served in every mode (DEBUG on or off) so photos no longer
    # disappear when DEBUG=False (fix for ISS-01). `serve` blocks path traversal (../).
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
    path("", include("accounts.urls")),
    path("tasks/", include("tasks.urls")),
]
