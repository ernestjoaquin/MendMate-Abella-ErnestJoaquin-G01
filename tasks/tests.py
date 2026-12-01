
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from .models import Category, Task


PASSWORD = "StrongPass#2026"


def make_user(username, role):
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password=PASSWORD,
        role=role,
    )


class TaskFeatureTests(TestCase):

    def setUp(self):
        self.poster = make_user("poster1", User.Role.POSTER)
        self.other_poster = make_user("poster2", User.Role.POSTER)
        self.helper = make_user("helper1", User.Role.HELPER)
        self.second_helper = make_user("helper2", User.Role.HELPER)

        self.category, created = Category.objects.get_or_create(name="Cleaning")

        self.valid_data = {
            "category": self.category.pk,
            "title": "House Cleaning",
            "description": "I need help cleaning my house this weekend.",
            "location_area": "Lahug",
            "budget": "500",
            "preferred_date": (
                timezone.localdate() + timedelta(days=2)
            ).isoformat(),
        }

        self.task = Task.objects.create(
            poster=self.poster,
            category=self.category,
            title="House Cleaning",
            description="I need help cleaning my house this weekend.",
            location_area="Lahug",
            budget=500,
            preferred_date=timezone.localdate() + timedelta(days=2),
        )

    # TEST 1: Poster can successfully create a task
    def test_poster_can_create_task(self):
        self.client.login(username="poster1", password=PASSWORD)

        response = self.client.post(
            reverse("task_create"),
            self.valid_data,
        )

        self.assertEqual(Task.objects.count(), 2)

        new_task = Task.objects.exclude(pk=self.task.pk).get()

        self.assertEqual(new_task.poster, self.poster)
        self.assertEqual(new_task.status, Task.Status.OPEN)
        self.assertRedirects(
            response,
            reverse("task_detail", args=[new_task.pk]),
        )

    # TEST 2: Invalid task details are rejected
    def test_invalid_task_details_are_rejected(self):
        self.client.login(username="poster1", password=PASSWORD)

        invalid_data = {
            **self.valid_data,
            "title": "Bad",
            "description": "Too short",
            "budget": "0",
        }

        response = self.client.post(
            reverse("task_create"),
            invalid_data,
        )

        self.assertEqual(Task.objects.count(), 1)
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "The title must be at least 5 characters long.",
        )

    # TEST 3: Login is required to create a task
    def test_login_required_to_create_task(self):
        response = self.client.get(reverse("task_create"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('task_create')}",
        )

    # TEST 4: Poster cannot view another poster's task
    def test_poster_cannot_view_another_users_task(self):
        self.client.login(username="poster2", password=PASSWORD)

        response = self.client.get(
            reverse("task_detail", args=[self.task.pk])
        )

        self.assertEqual(response.status_code, 404)

    def test_poster_cannot_update_another_users_task(self):
        self.client.login(username="poster2", password=PASSWORD)

        response = self.client.post(
            reverse("task_update", args=[self.task.pk]),
            self.valid_data,
        )

        self.assertEqual(response.status_code, 404)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "House Cleaning")

    # TEST 5: Helper can accept an open task
    def test_helper_can_accept_open_task(self):
        self.client.login(username="helper1", password=PASSWORD)

        response = self.client.post(
            reverse("task_accept", args=[self.task.pk])
        )

        self.task.refresh_from_db()

        self.assertEqual(self.task.helper, self.helper)
        self.assertEqual(self.task.status, Task.Status.ACCEPTED)
        self.assertRedirects(
            response,
            reverse("task_detail", args=[self.task.pk]),
        )

    # TEST 6: Another Helper cannot accept an already accepted task
    def test_second_helper_cannot_accept_accepted_task(self):
        self.task.helper = self.helper
        self.task.status = Task.Status.ACCEPTED
        self.task.save()

        self.client.login(username="helper2", password=PASSWORD)

        self.client.post(
            reverse("task_accept", args=[self.task.pk])
        )

        self.task.refresh_from_db()

        self.assertEqual(self.task.helper, self.helper)
        self.assertEqual(self.task.status, Task.Status.ACCEPTED)

    # TEST 7: Helper cannot exceed the three-active-task limit
    def test_helper_cannot_exceed_active_task_limit(self):
        for number in range(3):
            Task.objects.create(
                poster=self.poster,
                helper=self.helper,
                category=self.category,
                title=f"Accepted Task {number}",
                description="This is an accepted task for testing.",
                location_area="Lahug",
                budget=500,
                preferred_date=timezone.localdate() + timedelta(days=2),
                status=Task.Status.ACCEPTED,
            )

        self.client.login(username="helper1", password=PASSWORD)

        self.client.post(
            reverse("task_accept", args=[self.task.pk])
        )

        self.task.refresh_from_db()

        self.assertEqual(self.task.status, Task.Status.OPEN)
        self.assertIsNone(self.task.helper)

    # TEST 8: Poster cannot edit an accepted task
    def test_poster_cannot_edit_accepted_task(self):
        self.task.helper = self.helper
        self.task.status = Task.Status.ACCEPTED
        self.task.save()

        self.client.login(username="poster1", password=PASSWORD)

        response = self.client.post(
            reverse("task_update", args=[self.task.pk]),
            {
                **self.valid_data,
                "title": "Changed Task Title",
            },
        )

        self.task.refresh_from_db()

        self.assertEqual(self.task.title, "House Cleaning")
        self.assertRedirects(
            response,
            reverse("task_detail", args=[self.task.pk]),
        )

    def test_poster_can_reassign_accepted_task(self):
        self.task.helper = self.helper
        self.task.status = Task.Status.ACCEPTED
        self.task.save()
        self.client.login(username="poster1", password=PASSWORD)

        response = self.client.post(
            reverse("task_reassign", args=[self.task.pk]),
            {"helper": self.second_helper.pk},
            follow=True,
        )

        self.task.refresh_from_db()
        self.assertEqual(self.task.helper, self.second_helper)
        self.assertContains(response, "Task successfully reassigned")

    def test_reassignment_rejects_non_helper_and_preserves_assignment(self):
        self.task.helper = self.helper
        self.task.status = Task.Status.ACCEPTED
        self.task.save()
        self.client.login(username="poster1", password=PASSWORD)

        self.client.post(
            reverse("task_reassign", args=[self.task.pk]),
            {"helper": self.other_poster.pk},
        )

        self.task.refresh_from_db()
        self.assertEqual(self.task.helper, self.helper)

    def test_delete_requires_confirmation_before_post(self):
        self.client.login(username="poster1", password=PASSWORD)

        response = self.client.get(reverse("task_delete", args=[self.task.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Delete this task?")
        self.assertTrue(Task.objects.filter(pk=self.task.pk).exists())

    @override_settings(DEBUG=False)
    def test_unknown_url_uses_custom_not_found_page(self):
        response = self.client.get("/this-page-does-not-exist/")

        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Page not found", status_code=404)

    def test_budget_is_constrained_at_database_level(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Task.objects.create(
                    poster=self.poster,
                    category=self.category,
                    title="Invalid budget task",
                    description="This record has an invalid budget.",
                    location_area="Lahug",
                    budget=0,
                    preferred_date=timezone.localdate() + timedelta(days=2),
                )
