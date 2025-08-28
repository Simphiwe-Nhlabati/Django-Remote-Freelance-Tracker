"""
Celery beat schedules for periodic tasks.
"""
from __future__ import absolute_import
from datetime import timedelta
from celery.schedules import crontab

# Import settings to ensure the app is loaded when Celery starts
from .celery import app as celery_app

__all__ = ('celery_app',)

# Define the beat schedule
CELERY_BEAT_SCHEDULE = {
    # Daily at midnight - Update invoice statuses (overdue, recurring, etc.)
    'update-invoice-statuses-nightly': {
        'task': 'time_tracking.tasks.update_invoice_statuses',
        'schedule': crontab(hour=0, minute=0),  # Run daily at midnight
        'options': {
            'expires': 60 * 60 * 2,  # Expire after 2 hours if not started
            'queue': 'periodic',
        },
    },
    
    # Every 6 hours - Clean up old screenshots
    'cleanup-old-screenshots': {
        'task': 'time_tracking.tasks.cleanup_old_screenshots',
        'schedule': crontab(hour='*/6', minute=0),  # Run every 6 hours
        'args': (30,),  # 30 days retention
        'options': {
            'expires': 60 * 60,  # Expire after 1 hour if not started
            'queue': 'maintenance',
        },
    },
    
    # Every 4 hours - Process pending email notifications
    'process-email-queue': {
        'task': 'time_tracking.tasks.process_email_queue',
        'schedule': crontab(hour='*/4', minute=30),  # Run every 4 hours at :30
        'options': {
            'expires': 60 * 30,  # Expire after 30 minutes if not started
            'queue': 'emails',
        },
    },
    
    # Weekly on Monday at 1 AM - Generate weekly reports
    'generate-weekly-reports': {
        'task': 'time_tracking.tasks.generate_weekly_reports',
        'schedule': crontab(day_of_week=1, hour=1, minute=0),  # Monday 1 AM
        'options': {
            'expires': 60 * 60 * 3,  # Expire after 3 hours if not started
            'queue': 'reports',
        },
    },
    
    # First day of each month at 2 AM - Generate monthly reports and cleanup
    'monthly-maintenance': {
        'task': 'time_tracking.tasks.monthly_maintenance',
        'schedule': crontab(day_of_month=1, hour=2, minute=0),  # 1st of month at 2 AM
        'options': {
            'expires': 60 * 60 * 4,  # Expire after 4 hours if not started
            'queue': 'maintenance',
        },
    },
}

# Task routing configuration
CELERY_TASK_ROUTES = {
    'time_tracking.tasks.update_invoice_statuses': {'queue': 'periodic'},
    'time_tracking.tasks.cleanup_old_screenshots': {'queue': 'maintenance'},
    'time_tracking.tasks.generate_invoice_pdf': {'queue': 'pdf'},
    'time_tracking.tasks.send_invoice_email': {'queue': 'emails'},
    'time_tracking.tasks.process_email_queue': {'queue': 'emails'},
    'time_tracking.tasks.generate_weekly_reports': {'queue': 'reports'},
    'time_tracking.tasks.monthly_maintenance': {'queue': 'maintenance'},
}
