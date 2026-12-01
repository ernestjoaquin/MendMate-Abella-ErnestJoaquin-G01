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
    path("<int:pk>/accept/", views.task_accept, name="task_accept"),
    path("<int:pk>/withdraw/", views.task_withdraw, name="task_withdraw"),
    path("<int:pk>/reassign/", views.task_reassign, name="task_reassign"),
]
