
from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path("admin/", admin.site.urls),

    # Uploaded profile photos
    re_path(
        r"^media/(?P<path>.*)$",
        serve,
        {"document_root": settings.MEDIA_ROOT}
    ),

    # Account URLs
    path("", include("accounts.urls")),

    # Task URLs
    path("tasks/", include("tasks.urls")),

    # Chat URLs
    path("chat/", include("chat.urls")),

    path("notifications/", include("notifications.urls")),
]
