
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Notification


@login_required
def inbox(request):
    notification_list = Notification.objects.filter(
        recipient=request.user
    ).select_related(
        "actor"
    ).order_by("-created_at")

    unread_count = notification_list.filter(is_read=False).count()

    page = Paginator(notification_list, 15).get_page(
        request.GET.get("page")
    )

    return render(
        request,
        "notifications/inbox.html",
        {
            "page": page,
            "unread_count": unread_count,
        }
    )


@login_required
@require_POST
def mark_as_read(request, pk):
    notification = get_object_or_404(
        Notification,
        pk=pk,
        recipient=request.user
    )

    notification.is_read = True
    notification.save(update_fields=["is_read"])

    if notification.link:
        return redirect(notification.link)

    return redirect("notifications:inbox")


@login_required
@require_POST
def mark_all_read(request):
    Notification.objects.filter(
        recipient=request.user,
        is_read=False
    ).update(is_read=True)

    return redirect("notifications:inbox")
