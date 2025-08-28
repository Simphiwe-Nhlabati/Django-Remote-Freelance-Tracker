import logging
import os
from datetime import timedelta
from celery import shared_task
from celery.exceptions import MaxRetriesExceededError
from django.conf import settings
from django.core.mail import send_mail, EmailMessage, EmailMultiAlternatives, mail_admins
from django.core.cache import cache
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone
from .models import Invoice, Screenshot, TimeEntry, Project, UserProfile

logger = logging.getLogger(__name__)

# Cache timeouts (in seconds)
INVOICE_CACHE_TIMEOUT = 60 * 15  # 15 minutes
SCREENSHOT_CACHE_TIMEOUT = 60 * 60  # 1 hour
RATE_LIMIT_CACHE_TIMEOUT = 60 * 60  # 1 hour

def generate_pdf(invoice):
    """
    Generate PDF for an invoice and save it.
    This is a placeholder - implement actual PDF generation logic.
    
    Args:
        invoice: Invoice instance to generate PDF for
        
    Returns:
        str: Path to the generated PDF file
        
    Raises:
        Exception: If PDF generation fails
    """
    try:
        # This is a placeholder - replace with actual PDF generation
        # e.g., using reportlab, weasyprint, or a similar library
        pdf_path = f'invoices/pdfs/invoice_{invoice.id}.pdf'
        
        # Ensure the directory exists
        os.makedirs(os.path.dirname(pdf_path), exist_ok=True)
        
        # In a real implementation, you would generate the PDF here
        # For example:
        # from reportlab.pdfgen import canvas
        # c = canvas.Canvas(pdf_path)
        # c.drawString(100, 800, f"Invoice #{invoice.id}")
        # ... add more content ...
        # c.save()
        
        # Save the invoice with the PDF path
        invoice.pdf_file = pdf_path
        invoice.save(update_fields=['pdf_file'])
        
        logger.info(f'Generated PDF for invoice {invoice.id} at {pdf_path}')
        return pdf_path
        
    except Exception as e:
        logger.error(f'Error generating PDF for invoice {invoice.id}: {str(e)}', exc_info=True)
        raise

@shared_task(bind=True, max_retries=3, default_retry_delay=60, rate_limit='5/m')
def generate_invoice_pdf(self, invoice_id):
    """
    Generate a PDF for an invoice with retry logic and caching.
    
    Args:
        invoice_id: ID of the invoice to generate PDF for
        
    Returns:
        str: Path to the generated PDF file, or None if generation failed
    """
    cache_key = f'invoice_pdf_generation_{invoice_id}'
    
    # Check if PDF generation is already in progress
    if cache.get(cache_key):
        logger.warning(f'PDF generation already in progress for invoice {invoice_id}')
        return None
    
    try:
        # Set lock to prevent duplicate processing
        cache.set(cache_key, 'processing', timeout=300)  # 5 minute lock
        
        with transaction.atomic():
            # Select for update to prevent race conditions
            invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
            
            # Check if PDF already exists and is recent (within 1 day)
            if invoice.pdf_file:
                if hasattr(invoice.pdf_file, 'path') and os.path.exists(invoice.pdf_file.path):
                    mtime = os.path.getmtime(invoice.pdf_file.path)
                    if (timezone.now() - timezone.datetime.fromtimestamp(mtime, timezone.get_current_timezone())) < timedelta(days=1):
                        logger.info(f'Using existing PDF for invoice {invoice_id}')
                        return invoice.pdf_file.path
            
            logger.info(f'Generating PDF for invoice {invoice_id}')
            
            # Generate the PDF
            pdf_path = generate_pdf(invoice)
            
            # Invalidate any cached invoice data
            cache.delete(f'invoice_{invoice_id}_details')
            cache.delete(f'user_{invoice.client.id}_invoices')
            
            logger.info(f'Successfully generated PDF for invoice {invoice_id} at {pdf_path}')
            return pdf_path
            
    except Invoice.DoesNotExist:
        logger.error(f'Invoice {invoice_id} not found')
        return None
        
    except Exception as exc:
        logger.error(f'Error generating PDF for invoice {invoice_id}: {exc}', exc_info=True)
        try:
            # Exponential backoff for retries
            self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))
        except MaxRetriesExceededError:
            logger.error(f'Max retries exceeded for PDF generation of invoice {invoice_id}')
            # Notify admin of failure
            if settings.ADMINS:
                mail_admins(
                    f'PDF Generation Failed for Invoice {invoice_id}',
                    f'Failed to generate PDF after multiple attempts: {exc}'
                )
        return None
        
    finally:
        # Release lock
        cache.delete(cache_key)

@shared_task(bind=True, max_retries=3, default_retry_delay=300, rate_limit='2/h')
def update_invoice_statuses(self):
    """
    Update status of all invoices (e.g., mark overdue, process recurring invoices).
    This task is rate limited to prevent excessive database load.
    
    Returns:
        dict: Summary of the update operation
    ""
    cache_key = 'invoice_status_update_in_progress'
    
    # Check if update is already in progress
    if cache.get(cache_key):
        logger.warning('Invoice status update already in progress')
        return {'status': 'already_running'}
    
    try:
        # Set lock to prevent concurrent updates
        cache.set(cache_key, '1', timeout=1800)  # 30 minute lock
        
        logger.info('Starting invoice status update')
        now = timezone.now()
        updated_count = 0
        error_count = 0
        
        # Process overdue invoices
        overdue_invoices = Invoice.objects.filter(
            due_date__lt=now,
            status__in=['draft', 'sent', 'viewed']
        )
        
        for invoice in overdue_invoices:
            try:
                with transaction.atomic():
                    invoice.status = 'overdue'
                    invoice.save(update_fields=['status', 'updated_at'])
                    updated_count += 1
                    
                    # Send overdue notification if not sent recently
                    last_notification = cache.get(f'invoice_{invoice.id}_overdue_notification')
                    if not last_notification or (now - last_notification).days >= 7:
                        send_invoice_email.delay(invoice.id, 'overdue')
                        cache.set(
                            f'invoice_{invoice.id}_overdue_notification',
                            now,
                            timeout=60*60*24*7  # 1 week
                        )
                        
            except Exception as e:
                logger.error(f'Error updating status for invoice {invoice.id}: {e}', exc_info=True)
                error_count += 1
        
        # Process recurring invoices
        recurring_invoices = Invoice.objects.filter(
            is_recurring=True,
            next_recurring_date__lte=now,
            status__in=['paid', 'overdue']
        )
        
        for invoice in recurring_invoices:
            try:
                # Create new invoice based on the recurring one
                with transaction.atomic():
                    # Clone the invoice with a new ID and reset status
                    new_invoice = invoice
                    new_invoice.pk = None
                    new_invoice.status = 'draft'
                    new_invoice.invoice_number = f"{invoice.invoice_number}-R{now.strftime('%Y%m%d')}"
                    new_invoice.due_date = invoice.due_date + timedelta(days=30)  # Adjust based on terms
                    new_invoice.save()
                    
                    # Update the recurring invoice's next date
                    invoice.next_recurring_date = invoice.next_recurring_date + timedelta(days=30)  # Monthly
                    invoice.save(update_fields=['next_recurring_date', 'updated_at'])
                    
                    # Generate PDF and send email
                    generate_invoice_pdf.delay(new_invoice.id)
                    send_invoice_email.delay(new_invoice.id, 'invoice_issued')
                    
                    updated_count += 1
                    
            except Exception as e:
                logger.error(f'Error processing recurring invoice {invoice.id}: {e}', exc_info=True)
                error_count += 1
        
        logger.info(f'Completed invoice status update. Updated: {updated_count}, Errors: {error_count}')
        
        return {
            'status': 'completed',
            'updated_count': updated_count,
            'error_count': error_count,
            'timestamp': now.isoformat()
        }
        
    except Exception as exc:
        logger.error(f'Error in invoice status update task: {exc}', exc_info=True)
        try:
            self.retry(exc=exc, countdown=300)  # Retry after 5 minutes
        except MaxRetriesExceededError:
            logger.error('Max retries exceeded for invoice status update task')
            if settings.ADMINS:
                mail_admins(
                    'Invoice Status Update Failed',
                    f'Failed to complete invoice status update after multiple attempts: {exc}'
                )
        return {'status': 'failed', 'error': str(exc)}
        
    finally:
        # Release lock
        cache.delete(cache_key)
        
        # Schedule the next run
        update_invoice_statuses.apply_async(countdown=60*60)  # Run again in 1 hour

@shared_task(bind=True, max_retries=3, default_retry_delay=120, rate_limit='10/m')
def send_invoice_email(self, invoice_id, notification_type='invoice_issued'):
    """
    Send an invoice email with rate limiting and retry logic.
    
    Args:
        invoice_id: ID of the invoice
        notification_type: Type of notification (invoice_issued, payment_received, overdue, etc.)
        
    Returns:
        bool: True if email was sent successfully, False otherwise
    """
    rate_limit_key = f'email_rate_limit_{invoice_id}_{notification_type}'
    
    # Check rate limit
    if cache.get(rate_limit_key):
        logger.warning(f'Rate limit exceeded for {notification_type} email for invoice {invoice_id}')
        return False
    
    try:
        # Set rate limit
        cache.set(rate_limit_key, '1', timeout=60)  # 1 email per minute per notification type
        
        with transaction.atomic():
            # Get the invoice with related data
            invoice = Invoice.objects.select_related('client').get(pk=invoice_id)
            
            # Determine email template and subject based on notification type
            templates = {
                'invoice_issued': {
                    'subject': f"Invoice {invoice.id} has been issued",
                    'text': 'time_tracking/emails/invoice_issued.txt',
                    'html': 'time_tracking/emails/invoice_issued.html'
                },
                'payment_received': {
                    'subject': f"Payment Received for Invoice {invoice.id}",
                    'text': 'time_tracking/emails/payment_received.txt',
                    'html': 'time_tracking/emails/payment_received.html'
                },
                'overdue': {
                    'subject': f"Overdue: Invoice {invoice.id}",
                    'text': 'time_tracking/emails/invoice_overdue.txt',
                    'html': 'time_tracking/emails/invoice_overdue.html'
                }
            }
            
            template = templates.get(notification_type, templates['invoice_issued'])
            to_email = invoice.client.billing_email
            
            if not to_email:
                logger.error(f'No billing email for client {invoice.client.id}')
                return False
                
            context = {
                'invoice': invoice,
                'client': invoice.client,
                'site_url': getattr(settings, 'SITE_URL', 'http://example.com')
            }
            
            try:
                # Render email content
                text_content = render_to_string(template['text'], context)
                html_content = render_to_string(template['html'], context)
                
                # Create and send email
                email = EmailMultiAlternatives(
                    template['subject'],
                    text_content,
                    settings.DEFAULT_FROM_EMAIL,
                    [to_email],
                    reply_to=[settings.DEFAULT_FROM_EMAIL]
                )
                email.attach_alternative(html_content, "text/html")
                
                # Attach PDF if available
                if invoice.pdf_file:
                    if hasattr(invoice.pdf_file, 'path') and os.path.exists(invoice.pdf_file.path):
                        email.attach_file(invoice.pdf_file.path)
                
                email.send()
                logger.info(f'Sent {notification_type} email for invoice {invoice_id} to {to_email}')
                return True
                
            except Exception as e:
                logger.error(f'Error rendering email template for invoice {invoice_id}: {e}', exc_info=True)
                # Fall back to simple email if template rendering fails
                email = EmailMultiAlternatives(
                    template['subject'],
                    f"Please find attached invoice {invoice.id}.",
                    settings.DEFAULT_FROM_EMAIL,
                    [to_email]
                )
                if invoice.pdf_file and hasattr(invoice.pdf_file, 'path') and os.path.exists(invoice.pdf_file.path):
                    email.attach_file(invoice.pdf_file.path)
                email.send()
                logger.info(f'Sent fallback email for invoice {invoice_id} to {to_email}')
                return True
                
    except Invoice.DoesNotExist:
        logger.error(f'Invoice {invoice_id} not found for email sending')
        return False
        
    except Exception as exc:
        logger.error(f'Error sending {notification_type} email for invoice {invoice_id}: {exc}', exc_info=True)
        try:
            # Exponential backoff for retries
            self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))
        except MaxRetriesExceededError:
            logger.error(f'Max retries exceeded for sending {notification_type} email for invoice {invoice_id}')
            # Notify admin of failure
            if settings.ADMINS:
                mail_admins(
                    f'Email Sending Failed for Invoice {invoice_id}',
                    f'Failed to send {notification_type} email after multiple attempts: {exc}'
                )
        return False
        
    finally:
        # Clean up rate limit
        cache.delete(rate_limit_key)

@shared_task(bind=True, max_retries=3, default_retry_delay=300, rate_limit='1/h')
def cleanup_old_screenshots(self, retention_days=30, batch_size=100):
    """
    Clean up old screenshots that are older than the specified retention period.
    
    Args:
        retention_days: Number of days to retain screenshots (default: 30)
        batch_size: Maximum number of screenshots to process in one run (default: 100)
        
    Returns:
        dict: Summary of the cleanup operation
    """
    cache_key = 'screenshot_cleanup_in_progress'
    
    # Check if cleanup is already in progress
    if cache.get(cache_key):
        logger.warning('Screenshot cleanup already in progress')
        return {'status': 'already_running'}
    
    try:
        # Set lock to prevent concurrent cleanup
        cache.set(cache_key, '1', timeout=3600)  # 1 hour lock
        
        cutoff = timezone.now() - timezone.timedelta(days=retention_days)
        logger.info(f'Starting cleanup of screenshots older than {cutoff}')
        
        # Get old screenshots in batches to avoid memory issues
        old_screens = Screenshot.objects.filter(
            created_at__lt=cutoff
        ).select_related('user').order_by('created_at')[:batch_size]
        
        deleted_count = 0
        error_count = 0
        
        for screenshot in old_screens:
            try:
                # Delete file if it exists
                if screenshot.file:
                    try:
                        if hasattr(screenshot.file, 'path') and os.path.exists(screenshot.file.path):
                            os.remove(screenshot.file.path)
                            logger.debug(f'Deleted file: {screenshot.file.path}')
                    except OSError as e:
                        logger.error(f'Error deleting file {screenshot.file.path}: {e}')
                        error_count += 1
                        continue
                
                # Delete the database record
                screenshot_id = screenshot.id
                screenshot.delete()
                deleted_count += 1
                logger.debug(f'Deleted screenshot record: {screenshot_id}')
                
            except Exception as e:
                logger.error(f'Error processing screenshot {screenshot.id}: {e}', exc_info=True)
                error_count += 1
                
        logger.info(f'Cleanup completed. Deleted {deleted_count} screenshots. Errors: {error_count}')
        
        # Check if there are more screenshots to process
        remaining = Screenshot.objects.filter(created_at__lt=cutoff).exists()
        if remaining:
            logger.info('More screenshots to process, scheduling next batch')
            self.apply_async(
                args=[retention_days, batch_size],
                countdown=60  # Wait 1 minute before processing next batch
            )
        
        return {
            'status': 'completed',
            'deleted_count': deleted_count,
            'error_count': error_count,
            'more_remaining': remaining
        }
        
    except Exception as exc:
        logger.error(f'Error in screenshot cleanup task: {exc}', exc_info=True)
        try:
            self.retry(exc=exc, countdown=300)  # Retry after 5 minutes
        except MaxRetriesExceededError:
            logger.error('Max retries exceeded for screenshot cleanup task')
            if settings.ADMINS:
                mail_admins(
                    'Screenshot Cleanup Failed',
                    f'Failed to complete screenshot cleanup after multiple attempts: {exc}'
                )
        return {'status': 'failed', 'error': str(exc)}
        
    finally:
        # Release lock
        cache.delete(cache_key)
