"""
Email queue processing tasks for the time tracking application.
"""
import logging
from datetime import datetime, timedelta
from typing import List, Optional

from celery import shared_task
from celery.exceptions import MaxRetriesExceededError
from django.conf import settings
from django.core.cache import cache
from django.core.mail import EmailMessage, get_connection
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from time_tracking.models import EmailQueue, EmailTemplate, Notification

logger = logging.getLogger(__name__)

# Lock timeout in seconds (10 minutes)
EMAIL_PROCESSING_LOCK_TIMEOUT = 600
# Maximum number of emails to process in one batch
EMAIL_BATCH_SIZE = 50
# Maximum number of retries for failed email sends
MAX_EMAIL_RETRIES = 3
# Time to wait between retries in seconds
EMAIL_RETRY_DELAY = 300  # 5 minutes


def get_email_processing_lock() -> bool:
    """
    Acquire a distributed lock for email processing.
    Returns True if the lock was acquired, False otherwise.
    """
    return cache.add('email_processing_lock', 'true', timeout=EMAIL_PROCESSING_LOCK_TIMEOUT)


def release_email_processing_lock() -> None:
    """Release the distributed lock for email processing."""
    cache.delete('email_processing_lock')


@shared_task(
    bind=True,
    max_retries=MAX_EMAIL_RETRIES,
    default_retry_delay=EMAIL_RETRY_DELAY,
    rate_limit='10/m',  # Max 10 emails per minute
    queue='emails',
)
def process_email_queue(self, batch_size: int = EMAIL_BATCH_SIZE) -> dict:
    """
    Process pending emails from the queue.
    
    Args:
        batch_size: Maximum number of emails to process in this batch
        
    Returns:
        dict: Processing statistics
    """
    # Check if another instance is already processing emails
    if not get_email_processing_lock():
        logger.warning("Email processing is already in progress by another worker")
        return {"status": "skipped", "reason": "Another process is already running"}
    
    try:
        stats = {
            "processed": 0,
            "succeeded": 0,
            "failed": 0,
            "retried": 0,
            "started_at": timezone.now().isoformat(),
        }
        
        # Get pending emails, ordered by priority and creation time
        pending_emails = (
            EmailQueue.objects
            .filter(status=EmailQueue.Status.PENDING)
            .select_related('template')
            .order_by('priority', 'created_at')[:batch_size]
        )
        
        if not pending_emails.exists():
            logger.info("No pending emails to process")
            return {"status": "completed", **stats, "reason": "No pending emails"}
        
        logger.info(f"Processing {len(pending_emails)} pending emails")
        
        # Process emails in a transaction
        with transaction.atomic():
            for email in pending_emails:
                try:
                    # Mark as processing
                    email.status = EmailQueue.Status.PROCESSING
                    email.attempts += 1
                    email.last_attempt = timezone.now()
                    email.save(update_fields=['status', 'attempts', 'last_attempt', 'updated_at'])
                    
                    # Process the email
                    result = send_email.delay(
                        email_id=email.id,
                        subject=email.subject,
                        recipient_list=email.recipient_list,
                        template_name=email.template.name if email.template else None,
                        context=email.context or {},
                        from_email=email.from_email,
                        reply_to=email.reply_to,
                        cc=email.cc,
                        bcc=email.bcc,
                    )
                    
                    # Store the task ID for tracking
                    email.task_id = result.id
                    email.save(update_fields=['task_id', 'updated_at'])
                    
                    stats['processed'] += 1
                    stats['succeeded'] += 1
                    
                except Exception as e:
                    logger.error(f"Failed to process email {email.id}: {str(e)}", exc_info=True)
                    email.status = EmailQueue.Status.FAILED
                    email.error = str(e)[:255]  # Truncate error message
                    email.save(update_fields=['status', 'error', 'updated_at'])
                    stats['failed'] += 1
                    
                    # Retry with exponential backoff
                    if email.attempts < MAX_EMAIL_RETRIES:
                        try:
                            self.retry(exc=e, countdown=EMAIL_RETRY_DELAY * (2 ** (email.attempts - 1)))
                            stats['retried'] += 1
                        except MaxRetriesExceededError:
                            logger.error(f"Max retries exceeded for email {email.id}")
                    
        return {"status": "completed", **stats}
        
    except Exception as e:
        logger.error(f"Error processing email queue: {str(e)}", exc_info=True)
        raise self.retry(exc=e, countdown=EMAIL_RETRY_DELAY)
        
    finally:
        # Always release the lock
        release_email_processing_lock()


@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=300,  # 5 minutes
    queue='emails',
)
def send_email(
    self,
    email_id: int,
    subject: str,
    recipient_list: list,
    template_name: Optional[str] = None,
    context: Optional[dict] = None,
    from_email: Optional[str] = None,
    reply_to: Optional[list] = None,
    cc: Optional[list] = None,
    bcc: Optional[list] = None,
) -> dict:
    """
    Send an email using Django's email backend.
    
    Args:
        email_id: ID of the EmailQueue record
        subject: Email subject
        recipient_list: List of recipient email addresses
        template_name: Name of the template to use (optional)
        context: Context data for the template (optional)
        from_email: Sender email address (defaults to settings.DEFAULT_FROM_EMAIL)
        reply_to: List of reply-to email addresses (optional)
        cc: List of CC email addresses (optional)
        bcc: List of BCC email addresses (optional)
        
    Returns:
        dict: Result of the email sending operation
    """
    email = EmailQueue.objects.get(id=email_id)
    
    try:
        # Update context with common variables
        context = context or {}
        context.update({
            'site_name': getattr(settings, 'SITE_NAME', 'Time Tracking App'),
            'site_domain': getattr(settings, 'SITE_DOMAIN', 'example.com'),
            'current_year': datetime.now().year,
            'unsubscribe_url': getattr(settings, 'UNSUBSCRIBE_URL', ''),
        })
        
        # Render email body from template or use plain text
        if template_name:
            try:
                # Try to find and use the specified template
                template = EmailTemplate.objects.get(name=template_name, is_active=True)
                message = template.render(context)
                content_subtype = 'html' if template.content_type == 'html' else 'plain'
            except EmailTemplate.DoesNotExist:
                logger.warning(f"Template '{template_name}' not found, using default")
                message = render_to_string('emails/default.txt', context)
                content_subtype = 'plain'
        else:
            message = render_to_string('emails/default.txt', context)
            content_subtype = 'plain'
        
        # Create email message
        email_msg = EmailMessage(
            subject=subject,
            body=message,
            from_email=from_email or settings.DEFAULT_FROM_EMAIL,
            to=recipient_list,
            cc=cc or [],
            bcc=bcc or [],
            reply_to=reply_to or [],
        )
        
        # Set content type
        email_msg.content_subtype = content_subtype
        
        # Send email using a single connection for the batch
        with get_connection() as connection:
            email_msg.connection = connection
            email_msg.send(fail_silently=False)
        
        # Update email status
        email.status = EmailQueue.Status.SENT
        email.sent_at = timezone.now()
        email.save(update_fields=['status', 'sent_at', 'updated_at'])
        
        # Create notification if needed
        if email.user and email.notification_type:
            Notification.objects.create(
                user=email.user,
                notification_type=email.notification_type,
                title=f"Email sent: {subject}",
                message=f"Email was sent to {', '.join(recipient_list)}",
                related_object=email,
            )
        
        logger.info(f"Email {email_id} sent successfully to {', '.join(recipient_list)}")
        return {"status": "success", "email_id": email_id, "recipients": recipient_list}
        
    except Exception as e:
        logger.error(f"Failed to send email {email_id}: {str(e)}", exc_info=True)
        
        # Update email status
        email.status = EmailQueue.Status.FAILED
        email.error = str(e)[:255]  # Truncate error message
        email.save(update_fields=['status', 'error', 'updated_at'])
        
        # Retry if needed
        if email.attempts < MAX_EMAIL_RETRIES:
            raise self.retry(exc=e, countdown=EMAIL_RETRY_DELAY * (2 ** (email.attempts - 1)))
        
        return {"status": "failed", "email_id": email_id, "error": str(e)}


@shared_task(queue='emails')
def send_notification_email(notification_id: int) -> dict:
    """
    Send an email notification based on a notification object.
    
    Args:
        notification_id: ID of the Notification record
        
    Returns:
        dict: Result of the email sending operation
    """
    try:
        notification = Notification.objects.get(id=notification_id)
        
        # Skip if email already sent or no user email
        if not notification.user or not notification.user.email:
            return {"status": "skipped", "reason": "No recipient email"}
            
        if notification.email_sent:
            return {"status": "skipped", "reason": "Email already sent"}
        
        # Create email queue entry
        email = EmailQueue.objects.create(
            user=notification.user,
            subject=notification.title,
            recipient_list=[notification.user.email],
            template_name=notification.notification_type,
            context={
                'notification': notification,
                'message': notification.message,
                'action_url': notification.action_url,
            },
            notification_type=notification.notification_type,
            priority=EmailQueue.Priority.HIGH if notification.is_urgent else EmailQueue.Priority.NORMAL,
        )
        
        # Mark notification as sent
        notification.email_sent = True
        notification.email_sent_at = timezone.now()
        notification.save(update_fields=['email_sent', 'email_sent_at', 'updated_at'])
        
        logger.info(f"Created email queue entry {email.id} for notification {notification_id}")
        return {"status": "queued", "email_id": email.id, "notification_id": notification_id}
        
    except Exception as e:
        logger.error(f"Failed to send notification email {notification_id}: {str(e)}", exc_info=True)
        return {"status": "failed", "notification_id": notification_id, "error": str(e)}
