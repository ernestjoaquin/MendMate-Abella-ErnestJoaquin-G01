from django.shortcuts import render


def csrf_failure(request, reason=""):
    """Friendly page when a form is submitted without a valid CSRF token (instead of the raw Django error)."""
    return render(request, "403_csrf.html", status=403)
