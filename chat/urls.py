
from django.urls import path

from . import views

app_name = "chat"

urlpatterns = [
    path("", views.inbox, name="inbox"),
    path(
        "task/<int:task_id>/",
        views.task_conversation,
        name="task_conversation"
    ),
    path(
        "<int:conversation_id>/",
        views.conversation_detail,
        name="conversation_detail"
    ),
]
