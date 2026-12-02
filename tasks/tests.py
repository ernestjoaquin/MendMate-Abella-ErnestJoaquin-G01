from django.test import TestCase, override_settings
from django.urls import reverse


class TaskTests(TestCase):
    def test_nonexistent_task_id_returns_404_without_crashing(self):
        self.login(self.pat)
        for name in ("task_detail", "task_update", "task_delete"):
            response = self.client.get(reverse(name, args=[99999]))
            self.assertEqual(response.status_code, 404, msg=name)

    @override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"])
    def test_custom_404_template_renders_when_debug_false(self):
        self.login(self.pat)
        response = self.client.get(reverse("task_detail", args=[99999]))
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "Page Not Found", status_code=404)