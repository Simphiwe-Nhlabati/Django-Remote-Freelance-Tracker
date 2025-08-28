# time_tracking Django App for Remote Freelance Tracker (RFT)

## Overview
This app provides robust time tracking, approval workflows, invoicing, reporting, and optional screenshot monitoring for the RFT platform. It is production-ready, fully tested, and extensible.

## Features
- Manual time entry (start/end or duration)
- Per-freelancer, per-project, per-milestone rates with precedence
- Approval workflow: DRAFT → SUBMITTED → APPROVED/REJECTED
- Invoice creation from approved, billable entries (transactional, safe)
- Multi-currency, tax, and audit logging (django-simple-history)
- Reports: time/amount by project/user, CSV export
- Optional screenshot monitoring (with consent, retention, and access control)
- Celery background tasks for PDF, email, screenshot processing
- Full API with DRF ViewSets, filtering, pagination, and permissions

## Setup
1. Install requirements:
   ```bash
   pip install -r requirements.txt
   pip install django-simple-history celery redis django-environ
   ```
2. Add `time_tracking` and `simple_history` to `INSTALLED_APPS`.
3. Run migrations:
   ```bash
   python manage.py migrate
   ```
4. Configure environment variables (see below).
5. Start Celery worker and beat:
   ```bash
   celery -A <your_project> worker -l info
   celery -A <your_project> beat -l info
   ```

## Environment Variables
- `DJANGO_SETTINGS_MODULE` (your settings)
- `DATABASE_URL` (PostgreSQL)
- `REDIS_URL` (for Celery/locks)
- `MEDIA_ROOT`, `MEDIA_URL` (for file uploads)
- `USE_S3`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_STORAGE_BUCKET_NAME` (if using S3)
- `DEFAULT_FROM_EMAIL` (for notifications)
- `SCREENSHOT_RETENTION_DAYS` (default: 30)

## API Endpoints (examples)
- `GET /api/time-entries/` — list, filter, paginate
- `POST /api/time-entries/` — create
- `PATCH /api/time-entries/{id}/` — update
- `POST /api/time-entries/{id}/submit/` — submit
- `POST /api/time-entries/{id}/approve/` — approve
- `POST /api/invoices/create_from_time_entries/` — create invoice from time entries
- `GET /api/reports/time/` — aggregated report, supports `format=csv`
- `POST /api/screenshots/` — upload screenshot (with consent)

## Example curl sequence
```bash
# Create a time entry
curl -X POST -H "Authorization: Token <token>" -H "Content-Type: application/json" \
  -d '{"user":1,"project":1,"start":"2024-01-01T09:00:00Z","end":"2024-01-01T11:00:00Z","description":"Work"}' \
  http://localhost:8000/api/time-entries/

# Submit time entry
curl -X POST -H "Authorization: Token <token>" http://localhost:8000/api/time-entries/1/submit/

# Approve time entry (as client)
curl -X POST -H "Authorization: Token <client_token>" http://localhost:8000/api/time-entries/1/approve/

# Create invoice from time entries
curl -X POST -H "Authorization: Token <client_token>" -H "Content-Type: application/json" \
  -d '{"client_id":1,"time_entry_ids":[1],"currency":"ZAR"}' \
  http://localhost:8000/api/invoices/create_from_time_entries/

# Get time report (CSV)
curl -H "Authorization: Token <token>" http://localhost:8000/api/reports/time/?group_by=project&format=csv
```

## Running Tests
```bash
python manage.py test time_tracking
```

### Test names that should pass
- test_duration_calculation
- test_start_end_validation
- test_rate_precedence
- test_audit_log_created
- test_create_time_entry
- test_submit_and_approve
- test_permissions
- test_concurrent_invoice_creation
- test_report_aggregation
- test_csv_export

## Developer Notes
- Assumes custom user model (`settings.AUTH_USER_MODEL`).
- Uses `django-simple-history` for audit logging (recommended for maintainability).
- All monetary fields use `Decimal` and ISO 4217 codes.
- Screenshots are opt-in, with explicit consent and retention policy.
- All critical sections (invoice creation) use `transaction.atomic()` and `select_for_update()` for safety.
- For distributed deployments, consider enabling Redis lock in `services/invoicing.py`.
- All endpoints are paginated and filterable; use DRF’s built-in pagination.
- Use `black` and `flake8` for formatting and linting.

## TODOs / Future Improvements
- Add currency conversion support.
- Add more granular permissions (e.g., project roles).
- Add materialized views for heavy reporting.
- Add PDF template and real PDF generation logic.
- Add OpenAPI/Swagger schema generation.
- Add S3 encryption at rest for sensitive files.
