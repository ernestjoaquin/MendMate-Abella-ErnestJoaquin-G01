
from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
 

urlpatterns = [
    path("admin/", admin.site.urls),

    

    # Account URLs
    path("", include("accounts.urls")),

    # Task URLs
    path("tasks/", include("tasks.urls")),

    # Chat URLs
    path("chat/", include("chat.urls")),

    path("notifications/", include("notifications.urls")),
]
