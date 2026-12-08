
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import User

from notifications.models import Notification

from .forms import TaskApplicationForm, TaskFilterForm, TaskForm
from .models import Task, TaskApplication, TaskReview
from .review_forms import TaskReviewForm


POSTER, HELPER, ADMIN = User.Role.POSTER, User.Role.HELPER, User.Role.ADMIN


# ---------------------------------------------------------------- READ

def visible_tasks(user):
    """Ownership / role rules: which tasks may this user see?"""
    if user.role == ADMIN:
        return Task.objects.all()

    if user.role == POSTER:
        return Task.objects.filter(poster=user)

    return Task.objects.filter(
        Q(status=Task.Status.OPEN) | Q(helper=user)
    )


def active_job_count(helper):
    return Task.objects.filter(
        helper=helper,
        status=Task.Status.ACCEPTED
    ).count()


@role_required(POSTER, HELPER, ADMIN)
def task_list(request):
    """Posters: my tasks. Helpers: open tasks to browse. Admin: every task."""

    tasks = Task.objects.select_related("category", "poster", "helper")

    if request.user.role == POSTER:
        tasks = tasks.filter(poster=request.user)
        heading = "My tasks"

    elif request.user.role == HELPER:
        tasks = tasks.filter(status=Task.Status.OPEN)
        heading = "Available tasks"

    else:
        heading = "All tasks"

    filter_form = TaskFilterForm(request.GET)

    if filter_form.is_valid():
        data = filter_form.cleaned_data

        if data["q"]:
            q = data["q"].strip()
            tasks = tasks.filter(
                Q(title__icontains=q)
                | Q(description__icontains=q)
                | Q(location_area__icontains=q)
            )

        if data["category"]:
            tasks = tasks.filter(category=data["category"])

        if data["status"] and request.user.role != HELPER:
            tasks = tasks.filter(status=data["status"])

    page = Paginator(tasks, 8).get_page(request.GET.get("page"))

    params = request.GET.copy()
    params.pop("page", None)

    context = {
        "page": page,
        "filter_form": filter_form,
        "heading": heading,
        "querystring": params.urlencode(),
    }

    return render(request, "tasks/list.html", context)


@role_required(HELPER)
def my_jobs(request):
    """A helper's accepted tasks (current) and finished ones (history)."""

    mine = Task.objects.filter(
        helper=request.user
    ).select_related("category", "poster")

    context = {
        "active_jobs": mine.filter(status=Task.Status.ACCEPTED),
        "past_jobs": mine.exclude(status=Task.Status.ACCEPTED),
        "max_jobs": Task.MAX_ACTIVE_JOBS_PER_HELPER,
    }

    return render(request, "tasks/my_jobs.html", context)


@role_required(POSTER, HELPER, ADMIN)
def task_detail(request, pk):

    task = get_object_or_404(
        visible_tasks(request.user).select_related(
            "category", "poster", "helper"
        ),
        pk=pk
    )

    user = request.user
    is_owner = task.poster_id == user.id

    has_applied = (
        TaskApplication.objects.filter(
            task=task,
            helper=user
        )
        .exclude(status=TaskApplication.Status.WITHDRAWN)
        .exists()
        if user.role == HELPER else False
    )

    context = {
        "task": task,

        "can_edit": is_owner and task.is_open,

        "can_cancel": is_owner and task.status in (
            Task.Status.OPEN,
            Task.Status.ACCEPTED
        ),

        "can_complete": is_owner and task.is_accepted,

        "can_delete": user.role == ADMIN or (
            is_owner and not task.is_accepted
        ),

        "can_apply": (
            user.role == HELPER
            and task.is_open
            and not has_applied
        ),

        "has_applied": has_applied,

        "can_review_applications": is_owner,

        # Ratings and Reviews
        "can_review": (
            is_owner
            and task.status == Task.Status.COMPLETED
            and task.helper_id is not None
            and not TaskReview.objects.filter(task=task).exists()
        ),

        "can_withdraw": (
            user.role == HELPER
            and task.helper_id == user.id
            and task.is_accepted
        ),

        "jobs_left": (
            Task.MAX_ACTIVE_JOBS_PER_HELPER - active_job_count(user)
            if user.role == HELPER else None
        ),
    }

    return render(request, "tasks/detail.html", context)


# ---------------------------------------------------------------- CREATE

@role_required(POSTER)
def task_create(request):

    if request.method == "POST":
        form = TaskForm(request.POST)

        if form.is_valid():
            task = form.save(commit=False)
            task.poster = request.user
            task.save()

            messages.success(
                request,
                "Your task was posted. Helpers can now see it."
            )

            return redirect(task)

        messages.error(
            request,
            "Please fix the errors below and try again."
        )

    else:
        form = TaskForm(
            initial={"location_area": request.user.location_area}
        )

    return render(
        request,
        "tasks/form.html",
        {
            "form": form,
            "heading": "Post a task",
            "submit_label": "Post task"
        }
    )


# ---------------------------------------------------------------- UPDATE

@role_required(POSTER)
def task_update(request, pk):

    task = get_object_or_404(
        Task,
        pk=pk,
        poster=request.user
    )

    if not task.is_open:
        messages.error(
            request,
            "Only open tasks can be edited. Once a helper accepts, "
            "the details are locked."
        )
        return redirect(task)

    if request.method == "POST":
        form = TaskForm(request.POST, instance=task)

        if form.is_valid():
            form.save()
            messages.success(request, "Task updated.")
            return redirect(task)

        messages.error(
            request,
            "Please fix the errors below and try again."
        )

    else:
        form = TaskForm(instance=task)

    return render(
        request,
        "tasks/form.html",
        {
            "form": form,
            "heading": "Edit task",
            "submit_label": "Save changes",
            "task": task
        }
    )


@role_required(POSTER)
@require_POST
def task_cancel(request, pk):

    task = get_object_or_404(
        Task,
        pk=pk,
        poster=request.user
    )

    if task.status not in (
        Task.Status.OPEN,
        Task.Status.ACCEPTED
    ):
        messages.error(
            request,
            "This task can no longer be cancelled."
        )

    else:
        task.status = Task.Status.CANCELLED
        task.save()

        messages.success(request, "Task cancelled.")

    return redirect(task)


@role_required(POSTER)
@require_POST
def task_complete(request, pk):

    task = get_object_or_404(
        Task,
        pk=pk,
        poster=request.user
    )

    if not task.is_accepted:
        messages.error(
            request,
            "Only an accepted task can be marked as completed."
        )

    else:
        task.status = Task.Status.COMPLETED
        task.save()

        # Notify the assigned Helper.
        if task.helper_id:
            Notification.objects.create(
                recipient=task.helper,
                actor=request.user,
                notification_type=Notification.Type.TASK_COMPLETED,
                message=(
                    f"The Task Poster marked '{task.title}' as completed."
                ),
                link=reverse(
                    "task_detail",
                    kwargs={"pk": task.pk}
                )
            )

        messages.success(
            request,
            "Task marked as completed. Thank you for using MendMate!"
        )

    return redirect(task)


# ---------------------------------------------------------------- DELETE

@role_required(POSTER, ADMIN)
def task_delete(request, pk):

    if request.user.role == ADMIN:
        task = get_object_or_404(Task, pk=pk)

    else:
        task = get_object_or_404(
            Task,
            pk=pk,
            poster=request.user
        )

        if task.is_accepted:
            messages.error(
                request,
                "A helper already accepted this task. "
                "Cancel it first if you no longer need it."
            )
            return redirect(task)

    if request.method == "POST":
        task.delete()

        messages.success(request, "Task deleted.")

        return redirect("task_list")

    return render(
        request,
        "tasks/confirm_delete.html",
        {"task": task}
    )


# ---------------------------------------------------------------- HELPER ACTIONS

@role_required(HELPER)
def task_apply(request, pk):
    """Show an application form, then save the Helper's details for Poster review."""

    task = get_object_or_404(
        Task.objects.select_related("category", "poster"),
        pk=pk
    )

    if not task.is_open:
        messages.error(
            request,
            "Sorry, this task is no longer accepting applications."
        )
        return redirect("task_list")

    if task.poster_id == request.user.id:
        messages.error(
            request,
            "You cannot apply for your own task."
        )
        return redirect(task)

    existing = TaskApplication.objects.filter(
        task=task,
        helper=request.user
    ).first()

    if existing and existing.status != TaskApplication.Status.WITHDRAWN:
        messages.warning(
            request,
            "You have already applied for this task. "
            "Please wait for the Task Poster to review your application."
        )
        return redirect(task)

    if active_job_count(request.user) >= Task.MAX_ACTIVE_JOBS_PER_HELPER:
        messages.error(
            request,
            f"You already have {Task.MAX_ACTIVE_JOBS_PER_HELPER} "
            "active tasks. Finish one before applying for another."
        )
        return redirect(task)

    if request.method == "POST":
        form = TaskApplicationForm(request.POST)

        if form.is_valid():

            with transaction.atomic():

                # Lock the task and Helper to prevent simultaneous submissions.
                locked_task = get_object_or_404(
                    Task.objects.select_for_update(),
                    pk=pk
                )

                User.objects.select_for_update().get(
                    pk=request.user.pk
                )

                if not locked_task.is_open:
                    messages.error(
                        request,
                        "Sorry, this task is no longer accepting applications."
                    )
                    return redirect("task_list")

                if active_job_count(request.user) >= Task.MAX_ACTIVE_JOBS_PER_HELPER:
                    messages.error(
                        request,
                        f"You already have {Task.MAX_ACTIVE_JOBS_PER_HELPER} "
                        "active tasks. Finish one before applying for another."
                    )
                    return redirect(locked_task)

                application = (
                    TaskApplication.objects.select_for_update()
                    .filter(
                        task=locked_task,
                        helper=request.user
                    )
                    .first()
                )

                if application and application.status != TaskApplication.Status.WITHDRAWN:
                    messages.warning(
                        request,
                        "You have already applied for this task."
                    )
                    return redirect(locked_task)

                if application:
                    application.message = form.cleaned_data["message"]
                    application.availability = form.cleaned_data["availability"]
                    application.status = TaskApplication.Status.PENDING

                    application.save(
                        update_fields=[
                            "message",
                            "availability",
                            "status",
                            "updated_at"
                        ]
                    )

                else:
                    application = form.save(commit=False)
                    application.task = locked_task
                    application.helper = request.user
                    application.status = TaskApplication.Status.PENDING
                    application.save()

                # Notify the Task Poster about the new application.
                Notification.objects.create(
                    recipient=locked_task.poster,
                    actor=request.user,
                    notification_type=Notification.Type.APPLICATION_RECEIVED,
                    message=(
                        f"{request.user.display_name} applied for your task: "
                        f"{locked_task.title}."
                    ),
                    link=reverse(
                        "task_applications",
                        kwargs={"pk": locked_task.pk}
                    )
                )

            messages.success(
                request,
                "Your application has been submitted! "
                "The Task Poster can now review your message and availability."
            )

            return redirect(task)

        messages.error(
            request,
            "Please complete the application details below."
        )

    else:
        initial = {}

        if existing:
            initial = {
                "message": existing.message,
                "availability": existing.availability
            }

        form = TaskApplicationForm(initial=initial)

    return render(
        request,
        "tasks/application_form.html",
        {
            "task": task,
            "form": form
        }
    )


@role_required(HELPER)
@require_POST
def task_withdraw(request, pk):

    with transaction.atomic():

        task = get_object_or_404(
            Task.objects.select_for_update(),
            pk=pk,
            helper=request.user
        )

        if not task.is_accepted:
            messages.error(
                request,
                "You can only withdraw from a task that is still in progress."
            )

        else:
            TaskApplication.objects.filter(
                task=task,
                helper=request.user,
                status=TaskApplication.Status.ACCEPTED
            ).update(
                status=TaskApplication.Status.WITHDRAWN
            )

            task.helper = None
            task.status = Task.Status.OPEN

            task.save(
                update_fields=[
                    "helper",
                    "status",
                    "updated_at"
                ]
            )

            messages.success(
                request,
                "You withdrew from the task. It is open for other helpers again."
            )

    return redirect("my_jobs")


@role_required(POSTER)
@require_POST
def task_release(request, pk):

    with transaction.atomic():

        task = get_object_or_404(
            Task.objects.select_for_update(),
            pk=pk,
            poster=request.user
        )

        if task.helper is None or task.status != Task.Status.ACCEPTED:
            messages.error(
                request,
                "Only an assigned Helper can be released."
            )
            return redirect("task_detail", pk=task.pk)

        TaskApplication.objects.filter(
            task=task,
            helper=task.helper,
            status=TaskApplication.Status.ACCEPTED
        ).update(
            status=TaskApplication.Status.WITHDRAWN
        )

        task.helper = None
        task.status = Task.Status.OPEN

        task.save(
            update_fields=[
                "helper",
                "status",
                "updated_at"
            ]
        )

    messages.success(
        request,
        "Helper released. Your task is now open for other applications."
    )

    return redirect("task_detail", pk=task.pk)


@role_required(POSTER)
def task_applications(request, pk):

    task = get_object_or_404(
        Task.objects.select_related("category", "poster"),
        pk=pk,
        poster=request.user
    )

    applications = (
        task.applications
        .select_related("helper")
        .all()
    )

    return render(
        request,
        "tasks/applications.html",
        {
            "task": task,
            "applications": applications
        }
    )


@role_required(POSTER)
@require_POST
def application_decision(request, pk, application_id):

    action = request.POST.get("action")

    if action not in ("accept", "reject"):
        messages.error(
            request,
            "Invalid application decision."
        )
        return redirect("task_applications", pk=pk)

    with transaction.atomic():

        task = get_object_or_404(
            Task.objects.select_for_update(),
            pk=pk,
            poster=request.user
        )

        application = get_object_or_404(
            TaskApplication.objects.select_for_update(),
            pk=application_id,
            task=task
        )

        if not task.is_open:
            messages.error(
                request,
                "This task is no longer accepting applications."
            )
            return redirect("task_applications", pk=pk)

        if application.status != TaskApplication.Status.PENDING:
            messages.error(
                request,
                "This application has already been reviewed."
            )
            return redirect("task_applications", pk=pk)

        if action == "accept":

            User.objects.select_for_update().get(
                pk=application.helper_id
            )

            if active_job_count(application.helper) >= Task.MAX_ACTIVE_JOBS_PER_HELPER:
                messages.error(
                    request,
                    "This Helper already has the maximum number of active tasks."
                )
                return redirect("task_applications", pk=pk)

            task.helper = application.helper
            task.status = Task.Status.ACCEPTED

            task.save(
                update_fields=[
                    "helper",
                    "status",
                    "updated_at"
                ]
            )

            application.status = TaskApplication.Status.ACCEPTED

            application.save(
                update_fields=[
                    "status",
                    "updated_at"
                ]
            )

            # Notify the accepted Helper.
            Notification.objects.create(
                recipient=application.helper,
                actor=request.user,
                notification_type=Notification.Type.APPLICATION_ACCEPTED,
                message=(
                    f"Your application for '{task.title}' has been accepted!"
                ),
                link=reverse(
                    "task_detail",
                    kwargs={"pk": task.pk}
                )
            )

            # Notify other Helpers whose pending applications were rejected.
            other_pending = list(
                task.applications.filter(
                    status=TaskApplication.Status.PENDING
                )
                .exclude(pk=application.pk)
                .select_related("helper")
            )

            if other_pending:
                task.applications.filter(
                    status=TaskApplication.Status.PENDING
                ).exclude(
                    pk=application.pk
                ).update(
                    status=TaskApplication.Status.REJECTED
                )

                Notification.objects.bulk_create([
                    Notification(
                        recipient=other_application.helper,
                        actor=request.user,
                        notification_type=Notification.Type.APPLICATION_REJECTED,
                        message=(
                            f"Your application for '{task.title}' "
                            "was not accepted because another Helper was selected."
                        ),
                        link=reverse(
                            "task_detail",
                            kwargs={"pk": task.pk}
                        )
                    )
                    for other_application in other_pending
                ])

            messages.success(
                request,
                f"You accepted {application.helper}'s application!"
            )

        else:
            application.status = TaskApplication.Status.REJECTED

            application.save(
                update_fields=[
                    "status",
                    "updated_at"
                ]
            )

            # Notify the rejected Helper.
            Notification.objects.create(
                recipient=application.helper,
                actor=request.user,
                notification_type=Notification.Type.APPLICATION_REJECTED,
                message=(
                    f"Your application for '{task.title}' was not accepted."
                ),
                link=reverse(
                    "task_detail",
                    kwargs={"pk": task.pk}
                )
            )

            messages.success(
                request,
                "You rejected this application."
            )

    return redirect("task_applications", pk=pk)


# ---------------------------------------------------------------- RATINGS AND REVIEWS

@role_required(POSTER)
def task_review(request, pk):
    """Allow the Task Poster to review their assigned Helper after completion."""

    task = get_object_or_404(
        Task.objects.select_related("poster", "helper"),
        pk=pk,
        poster=request.user
    )

    # Only completed tasks with an assigned Helper can be reviewed.
    if task.status != Task.Status.COMPLETED or not task.helper_id:
        messages.error(
            request,
            "Only completed tasks with an assigned Helper can be reviewed."
        )
        return redirect("task_detail", pk=task.pk)

    # Prevent duplicate reviews.
    if TaskReview.objects.filter(task=task).exists():
        messages.info(
            request,
            "You have already submitted a review for this task."
        )
        return redirect("task_detail", pk=task.pk)

    if request.method == "POST":
        form = TaskReviewForm(request.POST)

        if form.is_valid():
            review = form.save(commit=False)

            review.task = task
            review.reviewer = request.user
            review.helper = task.helper

            try:
                review.full_clean()

                with transaction.atomic():
                    review.save()

                    # Notify the Helper about their new review.
                    Notification.objects.create(
                        recipient=task.helper,
                        actor=request.user,
                        notification_type=Notification.Type.NEW_REVIEW,
                        message=(
                            f"You received a new {review.rating}-star "
                            f"review for '{task.title}'."
                        ),
                        link=reverse(
                            "helper_profile",
                            kwargs={"pk": task.helper.pk}
                        )
                    )

            except ValidationError as error:
                form.add_error(None, error)

            else:
                messages.success(
                    request,
                    "Thank you! Your review has been submitted."
                )
                return redirect("task_detail", pk=task.pk)

    else:
        form = TaskReviewForm()

    return render(
        request,
        "tasks/review_form.html",
        {
            "task": task,
            "form": form
        }
    )
