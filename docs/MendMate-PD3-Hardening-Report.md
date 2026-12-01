# MendMate PD3 Hardening Report

## PD2 outstanding issues

- **ISS-01 — Profile photos are unavailable when `DEBUG=False`:** Not resolved in this increment. Production media needs a configured storage provider and credentials (and a bucket/container with an appropriate access policy). No storage provider or deployment credentials are present in the repository. Django's development media route must not be used as a production file server. Configure managed object storage in a later increment; until then, profile-photo uploads are saved locally and are not reliably served in production.
- **ISS-02 — Poster cannot reassign an accepted task:** Resolved. The task detail page now presents reassignment only to the owning poster for an accepted task; the POST endpoint checks poster ownership, validates the selected account is a helper, enforces the active-task limit, and reports success or failure.

## Hardening completed

- Kept server-side task form validation and added a database budget-range constraint.
- Locked task rows while cancelling, completing, or withdrawing to avoid stale concurrent status updates.
- Added custom 404 and 500 pages; invalid task IDs continue to return 404 responses.
- Added automated tests for reassignment, invalid reassignment input, blocked cross-user edits, delete confirmation, custom 404 handling, and the database budget constraint. The account feature tests remain in place.
- Task actions remain role-checked in views, use POST for state changes, and use CSRF tokens in forms.

## Verification

`python manage.py test` passes all tests. The project reuses Django's dedicated test database because the configured PostgreSQL service keeps pooled connections open and refuses to drop the database after a run. Tests still use Django's isolated test database and flush state between test cases.
