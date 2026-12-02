from django.shortcuts import render


class FriendlyMethodNotAllowedMiddleware:
    """Django answers a wrong HTTP method (e.g. opening a POST-only URL by typing it) with a blank 405 page.
    This shows the MendMate error page instead, and keeps the 405 status code."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if response.status_code == 405 and not response.content.strip():
            return render(request, "405.html", status=405)
        return response
