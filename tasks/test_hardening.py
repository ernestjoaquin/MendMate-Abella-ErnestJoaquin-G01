"""PD3 hardening tests: validation, error pages, access control, CSRF and database constraints."""
from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from .models import Task
from .tests import TaskTestCase


class ValidationHardeningTests(TaskTestCase):
    def test_valid_task_is_saved_once_and_redirects(self):  # valid input + redirect-after-POST
        self.login(self.pat)
        response = self.client.post(reverse("task_create"), self.form_data())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Task.objects.count(), 1)

    def test_invalid_input_saves_nothing(self):  # invalid input
        self.login(self.pat)
        for bad in ({"title": "ab"}, {"budget": "0"}, {"budget": "-5"}, {"budget": "abc"}, {"budget": "999999999"},
                    {"description": "short"}, {"category": "9999"}, {"preferred_date": "2000-01-01"},
                    {"preferred_date": "not-a-date"}, {"location_area": " "}):
            response = self.client.post(reverse("task_create"), self.form_data(**bad))
            self.assertEqual(response.status_code, 200, msg=bad)
            self.assertContains(response, "Please fix the errors below", msg_prefix=str(bad))
        self.assertEqual(Task.objects.count(), 0)

    def test_date_more_than_a_year_ahead_is_rejected(self):
        self.login(self.pat)
        far = (timezone.localdate() + timedelta(days=400)).isoformat()
        response = self.client.post(reverse("task_create"), self.form_data(preferred_date=far))
        self.assertContains(response, "within the next 12 months")

    def test_duplicate_open_title_is_rejected(self):
        self.make_task(title="Fix my laptop")
        self.login(self.pat)
        response = self.client.post(reverse("task_create"), self.form_data(title="  fix MY laptop "))
        self.assertContains(response, "already have an open task with this title")
        self.assertEqual(Task.objects.count(), 1)

    def test_other_poster_may_use_same_title(self):
        self.make_task()
        self.login(self.pam)
        self.client.post(reverse("task_create"), self.form_data())
        self.assertEqual(Task.objects.count(), 2)

    def test_expired_task_cannot_be_accepted(self):
        task = self.make_task()
        Task.objects.filter(pk=task.pk).update(preferred_date=timezone.localdate() - timedelta(days=1))
        self.login(self.hal)
        response = self.client.post(reverse("task_accept", args=[task.pk]), follow=True)
        self.assertContains(response, "preferred date has already passed")
        task.refresh_from_db()
        self.assertEqual(task.status, Task.Status.OPEN)


class ErrorPageTests(TaskTestCase):
    def test_unknown_url_shows_custom_404(self):
        response = self.client.get("/this/does/not/exist/")
        self.assertContains(response, "Page not found", status_code=404)
        self.assertNotContains(response, "Traceback", status_code=404)

    def test_unknown_task_id_is_404_for_every_role(self):
        allowed = {"pat": ("task_detail", "task_update", "task_delete"), "hal": ("task_detail",),
                   "boss": ("task_detail", "task_delete")}
        for user in (self.pat, self.hal, self.boss):
            self.client.logout()
            self.login(user)
            for name in allowed[user.username]:
                response = self.client.get(reverse(name, args=[999999]))
                self.assertContains(response, "Page not found", status_code=404, msg_prefix=f"{user.username} {name}")

    def test_non_numeric_id_is_404_not_crash(self):
        self.login(self.pat)
        self.assertEqual(self.client.get("/tasks/abc/").status_code, 404)

    def test_post_only_url_opened_by_get_shows_405_page(self):
        task = self.make_task()
        self.login(self.pat)
        response = self.client.get(reverse("task_cancel", args=[task.pk]))
        self.assertContains(response, "Action not allowed", status_code=405)

    def test_server_error_shows_custom_500_without_traceback(self):
        client = Client(raise_request_exception=False)
        client.login(username=self.pat.username, password="StrongPass#2026")
        from unittest import mock
        with mock.patch("tasks.views.Task.objects") as broken:
            broken.select_related.side_effect = RuntimeError("boom secret detail")
            response = client.get(reverse("task_list"))
        self.assertContains(response, "Something went wrong", status_code=500)
        self.assertNotContains(response, "boom secret detail", status_code=500)


class CsrfTests(TaskTestCase):
    def test_post_without_csrf_token_is_refused(self):
        client = Client(enforce_csrf_checks=True)
        client.login(username=self.pat.username, password="StrongPass#2026")
        response = client.post(reverse("task_create"), self.form_data())
        self.assertContains(response, "Session expired", status_code=403)
        self.assertEqual(Task.objects.count(), 0)

    def test_every_post_form_has_a_csrf_token(self):
        task = self.make_task(status=Task.Status.ACCEPTED, helper=self.hal)
        self.login(self.pat)
        html = self.client.get(task.get_absolute_url()).content.decode()
        self.assertEqual(html.count("<form method=\"post\""), html.count("csrfmiddlewaretoken"))
        self.assertContains(self.client.get(reverse("task_create")), "csrfmiddlewaretoken")
        open_task = self.make_task(title="Another open task")
        self.assertContains(self.client.get(reverse("task_delete", args=[open_task.pk])), "csrfmiddlewaretoken")


class AccessControlHardeningTests(TaskTestCase):
    def test_all_task_urls_require_login(self):
        task = self.make_task()
        for name in ("task_list", "task_create", "my_jobs"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 302, msg=name)
        for name in ("task_detail", "task_update", "task_delete", "task_cancel", "task_complete",
                     "task_accept", "task_withdraw", "task_release"):
            for method in (self.client.get, self.client.post):
                response = method(reverse(name, args=[task.pk]))
                self.assertEqual(response.status_code, 302, msg=name)
                self.assertIn(reverse("login"), response["Location"], msg=name)

    def test_changing_the_id_in_the_url_never_exposes_another_users_task(self):
        mine = self.make_task(poster=self.pat, title="Pat private task")
        theirs = self.make_task(poster=self.pam, title="Pam private task")
        self.login(self.pat)
        self.assertContains(self.client.get(reverse("task_detail", args=[mine.pk])), "Pat private task")
        for name in ("task_detail", "task_update", "task_delete"):
            self.assertEqual(self.client.get(reverse(name, args=[theirs.pk])).status_code, 404, msg=name)
        for name in ("task_cancel", "task_complete", "task_release"):
            self.assertEqual(self.client.post(reverse(name, args=[theirs.pk])).status_code, 404, msg=name)
        theirs.refresh_from_db()
        self.assertEqual((theirs.status, theirs.title), (Task.Status.OPEN, "Pam private task"))

    def test_helper_cannot_see_another_helpers_accepted_task(self):
        task = self.make_task(status=Task.Status.ACCEPTED, helper=self.hal)
        self.login(self.hank)
        self.assertEqual(self.client.get(task.get_absolute_url()).status_code, 404)
        self.assertEqual(self.client.post(reverse("task_withdraw", args=[task.pk])).status_code, 404)

    def test_poster_cannot_post_form_with_poster_or_status_fields(self):
        self.login(self.pat)
        self.client.post(reverse("task_create"), self.form_data(poster=self.pam.pk, status="completed", helper=self.hal.pk))
        task = Task.objects.get()
        self.assertEqual((task.poster, task.status, task.helper), (self.pat, Task.Status.OPEN, None))

    def test_search_text_is_escaped(self):
        self.make_task(title="<script>alert(1)</script> laptop")
        self.login(self.pat)
        response = self.client.get(reverse("task_list"), {"q": "<script>"})
        self.assertNotContains(response, "<script>alert(1)</script>")


class DatabaseIntegrityTests(TaskTestCase):
    def test_database_rejects_bad_budget(self):
        for budget in (Decimal("0"), Decimal("100001")):
            with self.assertRaises(IntegrityError), transaction.atomic():
                self.make_task(budget=budget)

    def test_database_rejects_poster_being_own_helper(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_task(helper=self.pat, status=Task.Status.ACCEPTED)

    def test_deleting_helper_reopens_nothing_but_keeps_task(self):
        task = self.make_task(status=Task.Status.ACCEPTED, helper=self.hal)
        self.hal.delete()
        task.refresh_from_db()
        self.assertIsNone(task.helper)  # SET_NULL: history is kept

    def test_list_page_uses_constant_number_of_queries(self):
        for i in range(6):
            self.make_task(title=f"Task number {i}")
        self.login(self.pat)
        with self.assertNumQueries(5):  # session, user, count, page, categories (no N+1 per task)
            self.client.get(reverse("task_list"))
