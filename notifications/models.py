
from django.conf import settings
from django.db import models


class Notification(models.Model):

    class Type(models.TextChoices):
        APPLICATION_RECEIVED = "application_received", "New Application"
        APPLICATION_ACCEPTED = "application_accepted", "Application Accepted"
        APPLICATION_REJECTED = "application_rejected", "Application Rejected"
        NEW_MESSAGE = "new_message", "New Message"
        TASK_COMPLETED = "task_completed", "Task Completed"
        NEW_REVIEW = "new_review", "New Review"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications"
    )

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_notifications"
    )

    notification_type = models.CharField(
        max_length=30,
        choices=Type.choices
    )

    message = models.CharField(max_length=255)

    link = models.CharField(max_length=255, blank=True)

    is_read = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["recipient", "is_read", "-created_at"],
                name="notif_rec_read_date_idx"
            )
        ]

    def __str__(self):
        return f"{self.recipient}: {self.message}"
