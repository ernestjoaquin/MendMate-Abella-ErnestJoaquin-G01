
from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from tasks.models import Category, Task
from .models import Conversation, Message


User = get_user_model()


class ChatTests(TestCase):

    def setUp(self):
        self.poster = User.objects.create_user(
            username="poster",
            email="poster@example.com",
            password="TestPass123!",
            role="poster"
        )

        self.helper = User.objects.create_user(
            username="helper",
            email="helper@example.com",
            password="TestPass123!",
            role="helper"
        )

        self.other_helper = User.objects.create_user(
            username="otherhelper",
            email="other@example.com",
            password="TestPass123!",
            role="helper"
        )

        self.category, _ = Category.objects.get_or_create(name="Cleaning")  

        self.task = Task.objects.create(
            poster=self.poster,
            helper=self.helper,
            category=self.category,
            title="House Cleaning",
            description="Help clean the house.",
            location_area="Bacolod City",
            budget=500,
            preferred_date=date(2027, 1, 15),
            status=Task.Status.ACCEPTED
        )

        self.conversation = Conversation.objects.create(
            task=self.task,
            poster=self.poster,
            helper=self.helper
        )

    def test_poster_can_access_conversation(self):
        self.client.force_login(self.poster)

        response = self.client.get(
            reverse(
                "chat:conversation_detail",
                args=[self.conversation.pk]
            )
        )

        self.assertEqual(response.status_code, 200)

    def test_helper_can_access_same_conversation(self):
        self.client.force_login(self.helper)

        response = self.client.get(
            reverse(
                "chat:conversation_detail",
                args=[self.conversation.pk]
            )
        )

        self.assertEqual(response.status_code, 200)

    def test_other_helper_cannot_access_conversation(self):
        self.client.force_login(self.other_helper)

        response = self.client.get(
            reverse(
                "chat:conversation_detail",
                args=[self.conversation.pk]
            )
        )

        self.assertEqual(response.status_code, 403)

    def test_poster_can_send_message(self):
        self.client.force_login(self.poster)

        response = self.client.post(
            reverse(
                "chat:conversation_detail",
                args=[self.conversation.pk]
            ),
            {"body": "Hello, I need help with this task."}
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Message.objects.filter(
                conversation=self.conversation,
                sender=self.poster,
                body="Hello, I need help with this task."
            ).exists()
        )

    def test_helper_can_reply(self):
        self.client.force_login(self.helper)

        self.client.post(
            reverse(
                "chat:conversation_detail",
                args=[self.conversation.pk]
            ),
            {"body": "Sure, I am available."}
        )

        self.assertTrue(
            Message.objects.filter(
                conversation=self.conversation,
                sender=self.helper
            ).exists()
        )

    def test_poster_can_start_task_conversation(self):
        Conversation.objects.all().delete()

        self.client.force_login(self.poster)

        response = self.client.get(
            reverse("chat:task_conversation", args=[self.task.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            Conversation.objects.filter(task=self.task).count(),
            1
        )

    def test_unassigned_task_cannot_start_conversation(self):
        unassigned_task = Task.objects.create(
            poster=self.poster,
            category=self.category,
            title="Unassigned Task",
            description="No Helper assigned yet.",
            location_area="Bacolod City",
            budget=300,
            preferred_date=date(2027, 1, 20)
        )

        self.client.force_login(self.poster)

        response = self.client.get(
            reverse("chat:task_conversation", args=[unassigned_task.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            Conversation.objects.filter(task=unassigned_task).exists()
        )

    def test_inbox_shows_participant_conversation(self):
        self.client.force_login(self.poster)

        response = self.client.get(reverse("chat:inbox"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "House Cleaning")
