import logging
from celery import shared_task
from celery.exceptions import MaxRetriesExceededError
from django.utils import timezone
from django.core.cache import cache
from django.conf import settings
from django.db import transaction

from .models import Invitation, FreelancerRequest, Project, Milestone, Activity

logger = logging.getLogger(__name__)

# Cache timeouts (in seconds)
PROJECT_CACHE_TIMEOUT = 60 * 15  # 15 minutes
MILESTONE_CACHE_TIMEOUT = 60 * 30  # 30 minutes
INVITATION_CACHE_TIMEOUT = 60 * 60  # 1 hour


def get_project_cache_key(project_id):
    return f'project_{project_id}'

def get_milestone_cache_key(milestone_id):
    return f'milestone_{milestone_id}'

def invalidate_project_cache(project_id):
    """Invalidate cache for a project and its related data."""
    cache.delete(get_project_cache_key(project_id))
    # Invalidate related caches
    cache.delete_pattern(f'project_{project_id}_milestones')
    cache.delete_pattern(f'project_{project_id}_activities')

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def cleanup_expired_invitations(self):
    """
    Task to mark expired invitations as EXPIRED.
    Implements retry logic and error handling.
    """
    try:
        now = timezone.now()
        expired_invitations = Invitation.objects.filter(
            status='PENDING',
            expires_at__lt=now
        )
        
        with transaction.atomic():
            expired_count = expired_invitations.update(status=Invitation.EXPIRED)
            # Invalidate related caches
            for invitation in expired_invitations:
                cache.delete(f'invitation_{invitation.id}')
            
            logger.info(f"Marked {expired_count} expired invitations as EXPIRED")
            return expired_count
    
    except Exception as exc:
        logger.error(f"Error in cleanup_expired_invitations: {exc}")
        try:
            self.retry(exc=exc)
        except MaxRetriesExceededError:
            logger.error("Max retries exceeded for cleanup_expired_invitations")
            raise

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def cleanup_expired_requests(self):
    """
    Task to mark expired freelancer requests as EXPIRED.
    Implements retry logic and error handling.
    """
    try:
        now = timezone.now()
        expired_requests = FreelancerRequest.objects.filter(
            status=FreelancerRequest.PENDING,
            expires_at__lt=now
        )
        
        with transaction.atomic():
            expired_count = expired_requests.update(status=FreelancerRequest.EXPIRED)
            # Invalidate related caches
            for request in expired_requests:
                cache.delete(f'freelancer_request_{request.id}')
            
            logger.info(f"Marked {expired_count} expired freelancer requests as EXPIRED")
            return expired_count
            
    except Exception as exc:
        logger.error(f"Error in cleanup_expired_requests: {exc}")
        try:
            self.retry(exc=exc)
        except MaxRetriesExceededError:
            logger.error("Max retries exceeded for cleanup_expired_requests")
            raise