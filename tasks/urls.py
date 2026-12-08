
from django.urls import path

from . import views

urlpatterns = [
    path("", views.task_list, name="task_list"),
    path("new/", views.task_create, name="task_create"),
    path("my-jobs/", views.my_jobs, name="my_jobs"),

    path("<int:pk>/", views.task_detail, name="task_detail"),
    path("<int:pk>/edit/", views.task_update, name="task_update"),
    path("<int:pk>/delete/", views.task_delete, name="task_delete"),
    path("<int:pk>/cancel/", views.task_cancel, name="task_cancel"),
    path("<int:pk>/complete/", views.task_complete, name="task_complete"),

    # Helper applications
    path("<int:pk>/apply/", views.task_apply, name="task_apply"),
    path("<int:pk>/withdraw/", views.task_withdraw, name="task_withdraw"),

    # Task Poster application review
    path("<int:pk>/applications/", views.task_applications, name="task_applications"),
    path(
        "<int:pk>/applications/<int:application_id>/decision/",
        views.application_decision,
        name="application_decision",
    ),
    path("<int:pk>/review/", views.task_review, name="task_review"),

    # Task Poster releases assigned Helper
    path("<int:pk>/release/", views.task_release, name="task_release"),
]
