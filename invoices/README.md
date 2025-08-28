# Invoices App for Remote Freelance Tracker (RFT)

## Overview
This app provides robust invoicing, payments, multi-currency, PDF generation, and reporting for the RFT Django project. It supports both client→freelancer and freelancer→client flows, with configurable permissions, background tasks, and extensibility.

## Features
- Invoice CRUD (default: clients only, configurable for freelancers)
- Atomic invoice numbering (per-client or global)
- Multi-currency with exchange rates and conversion
- PDF generation (WeasyPrint)
- Email and in-app notifications (SendGrid/Mailgun ready)
- Stripe/manual payments, webhook support
- Tax, discounts, and precise Decimal calculations
- Audit log and status history
- Aging reports and reminders
- S3 support for PDF storage (optional)
- Admin actions: generate PDF, send, mark paid/canceled

## Setup
1. Install requirements:
   ```bash
   pip install -r requirements.txt
   pip install weasyprint celery redis stripe django-storages
   ```
2. Add `invoices` to `INSTALLED_APPS` in `settings.py`.
3. Configure environment variables (see `.env.example`).
4. Run migrations:
   ```bash
   python manage.py migrate
   ```
5. Collect static files:
   ```bash
   python manage.py collectstatic
   ```

## Environment Variables
- `INVOICE_NUMBER_FORMAT` (default: `INV-{year}-{seq:06d}`)
- `ALLOW_FREELANCER_INVOICING` (default: `False`)
- `USE_S3` (default: `False`)
- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_STORAGE_BUCKET_NAME` (if S3 enabled)
- `EXCHANGE_API_KEY`, `EXCHANGE_API_URL` (for exchange rates)
- `STRIPE_API_KEY`, `STRIPE_WEBHOOK_SECRET` (for payments)
- `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, etc.

## Celery & Background Tasks
- Start Redis and Celery worker:
  ```bash
  celery -A hyper_rft worker -l info
  celery -A hyper_rft beat -l info
  ```
- If Celery is unavailable, use management commands for PDF and reminders.

## Stripe & Payments
- Set up Stripe keys in env vars.
- Webhook endpoint: `/api/payments/webhook/` (see views for details).
- Manual payments can be recorded via API or admin.

## S3 Storage
- Set `USE_S3=True` and configure AWS env vars.
- PDFs will be stored in S3; use signed URLs for secure access.

## Testing
- Run all tests:
  ```bash
  python manage.py test invoices
  ```

## API Endpoints
- `/api/invoices/` (CRUD, list, retrieve)
- `/api/invoices/<id>/send/` (POST)
- `/api/invoices/<id>/record_payment/` (POST)
- `/api/invoices/aging_report/` (GET)
- `/api/payments/` (record, retrieve)
- `/api/exchange-rates/` (list)

## Admin Actions
- Generate PDF
- Send invoice
- Mark as paid
- Mark as canceled

## Webhooks
- Stripe webhook: `/api/payments/webhook/`
- See `views.py` for idempotency and security notes.

## PDF & Email
- PDF template: `templates/invoices/pdf_invoice.html`
- Email templates: `invoices/emails/`

## Example .env
See `.env.example` for all required variables.