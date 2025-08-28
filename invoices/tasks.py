import logging
import os
from celery import shared_task
from celery.exceptions import MaxRetriesExceededError
from django.core.cache import cache
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.conf import settings
from django.db import transaction

from .models import Invoice, Payment, ExchangeRate, InvoiceHistory
from .services.pdf import generate_invoice_pdf

logger = logging.getLogger(__name__)

# Cache timeouts (in seconds)
INVOICE_CACHE_TIMEOUT = 60 * 15  # 15 minutes
PAYMENT_CACHE_TIMEOUT = 60 * 30  # 30 minutes
RATE_LIMIT_CACHE_TIMEOUT = 60 * 60  # 1 hour


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def generate_pdf_task(self, invoice_id):
    """
    Generate PDF for an invoice with retry logic and error handling.
    """
    cache_key = f'invoice_pdf_generation_{invoice_id}'
    
    # Check if PDF generation is already in progress
    if cache.get(cache_key):
        logger.warning(f'PDF generation already in progress for invoice {invoice_id}')
        return
    
    try:
        # Set lock
        cache.set(cache_key, 'processing', timeout=300)  # 5 minute lock
        
        with transaction.atomic():
            invoice = Invoice.objects.select_for_update().get(id=invoice_id)
            logger.info(f'Generating PDF for invoice {invoice_id}')
            
            # Generate the PDF
            pdf_path = generate_invoice_pdf(invoice)
            
            # Update the invoice with the PDF path
            invoice.pdf = pdf_path
            invoice.save(update_fields=['pdf'])
            
            logger.info(f'Successfully generated PDF for invoice {invoice_id}')
            return True
            
    except Invoice.DoesNotExist:
        logger.error(f'Invoice {invoice_id} not found')
        return False
        
    except Exception as exc:
        logger.error(f'Error generating PDF for invoice {invoice_id}: {exc}')
        try:
            self.retry(exc=exc)
        except MaxRetriesExceededError:
            logger.error(f'Max retries exceeded for PDF generation of invoice {invoice_id}')
            # Notify admin of failure
            if settings.ADMINS:
                from django.core.mail import mail_admins
                mail_admins(
                    f'PDF Generation Failed for Invoice {invoice_id}',
                    f'Failed to generate PDF after multiple attempts: {exc}'
                )
        return False
        
    finally:
        # Release lock
        cache.delete(cache_key)


@shared_task(bind=True, max_retries=3, default_retry_delay=120, rate_limit='10/m')
def send_invoice_email_task(self, invoice_id, notification_type='invoice_sent'):
    """
    Send invoice email with rate limiting and retry logic.
    
    Args:
        invoice_id: ID of the invoice to send
        notification_type: Type of notification (invoice_sent, payment_received, overdue, etc.)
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
            invoice = Invoice.objects.select_related('issuer', 'recipient').get(id=invoice_id)
            
            # Determine email template and subject based on notification type
            templates = {
                'invoice_sent': {
                    'subject': f"Invoice {invoice.number} from {invoice.issuer.full_name}",
                    'text': 'invoices/emails/invoice_sent.txt',
                    'html': 'invoices/emails/invoice_sent.html'
                },
                'payment_received': {
                    'subject': f"Payment Received for Invoice {invoice.number}",
                    'text': 'invoices/emails/payment_received.txt',
                    'html': 'invoices/emails/payment_received.html'
                },
                'overdue': {
                    'subject': f"Overdue: Invoice {invoice.number} from {invoice.issuer.full_name}",
                    'text': 'invoices/emails/invoice_overdue.txt',
                    'html': 'invoices/emails/invoice_overdue.html'
                }
            }
            
            template = templates.get(notification_type, templates['invoice_sent'])
            to_email = invoice.recipient.email
            context = {'invoice': invoice}
            
            # Render email content
            text_content = render_to_string(template['text'], context)
            html_content = render_to_string(template['html'], context)
            
            # Create and send email
            email = EmailMultiAlternatives(
                template['subject'],
                text_content,
                settings.DEFAULT_FROM_EMAIL,
                [to_email],
                reply_to=[invoice.issuer.email] if invoice.issuer.email else None
            )
            email.attach_alternative(html_content, "text/html")
            
            # Attach PDF if available
            if invoice.pdf and os.path.exists(invoice.pdf.path):
                email.attach_file(invoice.pdf.path)
            
            email.send()
            logger.info(f'Sent {notification_type} email for invoice {invoice_id} to {to_email}')
            return True
            
    except Invoice.DoesNotExist:
        logger.error(f'Invoice {invoice_id} not found for email sending')
        return False
        
    except Exception as exc:
        logger.error(f'Error sending {notification_type} email for invoice {invoice_id}: {exc}')
        try:
            self.retry(exc=exc)
        except MaxRetriesExceededError:
            logger.error(f'Max retries exceeded for sending {notification_type} email for invoice {invoice_id}')
            # Notify admin of failure
            if settings.ADMINS:
                from django.core.mail import mail_admins
                mail_admins(
                    f'Email Sending Failed for Invoice {invoice_id}',
                    f'Failed to send {notification_type} email after multiple attempts: {exc}'
                )
        return False
        
    finally:
        # Clean up rate limit
        cache.delete(rate_limit_key)


@shared_task
def mark_overdue_and_remind_task():
    from django.utils import timezone
    from .models import Invoice, InvoiceReminderSchedule
    today = timezone.now().date()
    overdue_invoices = Invoice.objects.filter(status__in=['sent', 'partially_paid'], due_date__lt=today)
    for invoice in overdue_invoices:
        invoice.status = 'overdue'
        invoice.save(update_fields=['status'])
        # Send reminder email
        send_invoice_overdue_email_task.delay(invoice.id)


@shared_task
def send_invoice_overdue_email_task(invoice_id):
    invoice = Invoice.objects.get(id=invoice_id)
    subject = f"Invoice {invoice.number} is overdue"
    to_email = invoice.recipient.email
    context = {'invoice': invoice}
    text_content = render_to_string('invoices/emails/invoice_overdue.txt', context)
    html_content = render_to_string('invoices/emails/invoice_overdue.html', context)
    email = EmailMultiAlternatives(subject, text_content, settings.DEFAULT_FROM_EMAIL, [to_email])
    email.attach_alternative(html_content, "text/html")
    if invoice.pdf:
        email.attach_file(invoice.pdf.path)
    email.send()

# If Celery is unavailable, you can run these as management commands for local/dev.