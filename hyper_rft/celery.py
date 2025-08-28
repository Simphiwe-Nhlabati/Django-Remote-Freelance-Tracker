import os
from celery import Celery
from django.conf import settings

# Set the default Django settings module
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hyper_rft.settings')

app = Celery('hyper_rft')

# Configure Celery using settings from Django settings.py
app.config_from_object('django.conf:settings', namespace='CELERY')

# Load task modules from all registered Django app configs
app.autodiscover_tasks(lambda: settings.INSTALLED_APPS)

# Import beat schedules from celery_schedules
from .celery_schedules import CELERY_BEAT_SCHEDULE, CELERY_TASK_ROUTES

# Update Celery configuration
app.conf.update(
    # Task result backend
    result_backend=settings.CELERY_RESULT_BACKEND,
    
    # Task serialization
    task_serializer='json',
    result_serializer='json',
    accept_content=['json'],
    
    # Timezone and localization
    timezone=settings.TIME_ZONE,
    enable_utc=True,
    
    # Task time limits
    task_time_limit=300,  # 5 minutes
    task_soft_time_limit=240,  # 4 minutes
    
    # Worker settings
    worker_prefetch_multiplier=1,  # Process one task at a time
    worker_max_tasks_per_child=100,  # Restart worker after 100 tasks
    
    # Beat settings
    beat_schedule=CELERY_BEAT_SCHEDULE,
    
    # Task routing
    task_routes=CELERY_TASK_ROUTES,
    
    # Task queues
    task_default_queue='default',
    task_queues={
        'default': {
            'exchange': 'default',
            'exchange_type': 'direct',
            'routing_key': 'default',
        },
        'periodic': {
            'exchange': 'periodic',
            'exchange_type': 'direct',
            'routing_key': 'periodic',
        },
        'emails': {
            'exchange': 'emails',
            'exchange_type': 'direct',
            'routing_key': 'emails',
        },
        'pdf': {
            'exchange': 'pdf',
            'exchange_type': 'direct',
            'routing_key': 'pdf',
        },
        'reports': {
            'exchange': 'reports',
            'exchange_type': 'direct',
            'routing_key': 'reports',
        },
        'maintenance': {
            'exchange': 'maintenance',
            'exchange_type': 'direct',
            'routing_key': 'maintenance',
        },
    },
)

# Error handling for tasks
@app.task(bind=True)
def debug_task(self):
    """Debug task to test Celery worker functionality."""
    print(f'Request: {self.request!r}')
