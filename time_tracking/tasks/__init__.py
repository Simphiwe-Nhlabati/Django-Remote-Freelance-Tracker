"""
Time tracking Celery tasks.

This module contains all Celery tasks for the time_tracking app.
"""
from .email_tasks import process_email_queue, send_email, send_notification_email
from .report_tasks import (
    generate_weekly_reports,
    generate_client_report,
    export_time_entries,
)

# This ensures that Celery can discover these tasks when autodiscover_tasks() is called
__all__ = [
    'process_email_queue',
    'send_email',
    'send_notification_email',
    'generate_weekly_reports',
    'generate_client_report',
    'export_time_entries',
]
