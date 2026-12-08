from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render

from tasks.models import Task

from .forms import MessageForm
from .models import Conversation, Message


@login_required
def inbox(request):
    conversations = (
        Conversation.objects
        .filter(
            Q(poster=request.user) |
            Q(helper=request.user)
        )
        .select_related("task", "poster", "helper")
        .prefetch_related("messages")
        .order_by("-updated_at")
    )

    return render(
        request,
        "chat/inbox.html",
        {"conversations": conversations}
    )


@login_required
def task_conversation(request, task_id):
    task = get_object_or_404(
        Task.objects.select_related("poster", "helper"),
        pk=task_id
    )

    if not task.helper_id:
        messages.error(
            request,
            "Chat becomes available after a Helper is assigned."
        )
        return redirect("task_detail", pk=task.pk)

    if request.user.pk not in (task.poster_id, task.helper_id):
        return HttpResponseForbidden(
            "You are not allowed to access this conversation."
        )

    conversation, created = Conversation.objects.get_or_create(
        task=task,
        helper=task.helper,
        defaults={"poster": task.poster}
    )

    return redirect(
        "chat:conversation_detail",
        conversation_id=conversation.pk
    )


@login_required
def conversation_detail(request, conversation_id):
    conversation = get_object_or_404(
        Conversation.objects.select_related(
            "task", "poster", "helper"
        ),
        pk=conversation_id
    )

    if request.user.pk not in (
        conversation.poster_id,
        conversation.helper_id
    ):
        return HttpResponseForbidden(
            "You are not allowed to access this conversation."
        )

    if request.method == "POST":
        form = MessageForm(request.POST)

        if form.is_valid():
            Message.objects.create(
                conversation=conversation,
                sender=request.user,
                body=form.cleaned_data["body"]
            )

            conversation.save(update_fields=["updated_at"])

            return redirect(
                "chat:conversation_detail",
                conversation_id=conversation.pk
            )
    else:
        form = MessageForm()

    chat_messages = conversation.messages.select_related(
        "sender"
    ).all()

    return render(
        request,
        "chat/conversation.html",
        {
            "conversation": conversation,
            "chat_messages": chat_messages,
            "form": form,
        }
    )