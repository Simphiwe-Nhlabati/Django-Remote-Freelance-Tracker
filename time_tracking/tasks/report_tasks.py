"""
Report generation tasks for the time tracking application.
"""
import csv
import io
import logging
import tempfile
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Union

import pandas as pd
from celery import shared_task
from celery.exceptions import MaxRetriesExceededError
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Count, F, Q, Sum, Value
from django.db.models.functions import Coalesce, Concat, TruncDate
from django.template.loader import render_to_string
from django.utils import timezone
from weasyprint import HTML

from time_tracking.models import (
    Client,
    Invoice,
    Project,
    TimeEntry,
    User,
    UserProfile,
)
from time_tracking.tasks.email_tasks import send_email
from time_tracking.utils.cache import get_cache_key, set_cache_value

logger = logging.getLogger(__name__)

# Lock timeout in seconds (30 minutes)
REPORT_GENERATION_LOCK_TIMEOUT = 1800
# Cache timeout for reports (1 hour)
REPORT_CACHE_TIMEOUT = 3600
# Maximum number of retries for report generation
MAX_REPORT_RETRIES = 3
# Time to wait between retries in seconds
REPORT_RETRY_DELAY = 300  # 5 minutes


def get_report_lock(report_type: str, report_id: Union[int, str]) -> bool:
    """
    Acquire a distributed lock for report generation.
    
    Args:
        report_type: Type of the report (e.g., 'weekly', 'monthly', 'client')
        report_id: Unique identifier for the report
        
    Returns:
        bool: True if the lock was acquired, False otherwise
    """
    lock_key = f'report_lock_{report_type}_{report_id}'
    return cache.add(lock_key, 'true', timeout=REPORT_GENERATION_LOCK_TIMEOUT)


def release_report_lock(report_type: str, report_id: Union[int, str]) -> None:
    """
    Release the distributed lock for report generation.
    
    Args:
        report_type: Type of the report
        report_id: Unique identifier for the report
    """
    lock_key = f'report_lock_{report_type}_{report_id}'
    cache.delete(lock_key)


@shared_task(
    bind=True,
    max_retries=MAX_REPORT_RETRIES,
    default_retry_delay=REPORT_RETRY_DELAY,
    rate_limit='5/h',  # Max 5 reports per hour
    queue='reports',
)
def generate_weekly_reports(self, user_id: Optional[int] = None, force: bool = False) -> dict:
    """
    Generate weekly timesheet reports for all active users or a specific user.
    
    Args:
        user_id: Optional user ID to generate report for a specific user
        force: If True, generate report even if it was recently generated
        
    Returns:
        dict: Report generation statistics
    """
    # Calculate date range (previous week)
    end_date = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    start_date = end_date - timedelta(days=7)
    
    # Generate a unique report ID for caching
    report_id = f'weekly_{start_date.date()}_{end_date.date()}'
    if user_id:
        report_id = f'{report_id}_user_{user_id}'
    
    # Check if report was recently generated
    cache_key = get_cache_key('weekly_report', report_id)
    if not force and cache.get(cache_key):
        logger.info(f"Weekly report {report_id} was recently generated, skipping")
        return {
            "status": "skipped",
            "reason": "Report was recently generated",
            "report_id": report_id,
        }
    
    # Acquire lock to prevent concurrent generation
    if not get_report_lock('weekly', report_id):
        logger.warning(f"Weekly report {report_id} generation is already in progress")
        return {
            "status": "skipped",
            "reason": "Report generation is already in progress",
            "report_id": report_id,
        }
    
    try:
        # Get active users or specific user
        user_filter = Q(is_active=True)
        if user_id:
            user_filter &= Q(id=user_id)
        
        users = User.objects.filter(user_filter).select_related('profile')
        
        if not users.exists():
            logger.warning("No active users found for weekly report generation")
            return {
                "status": "skipped",
                "reason": "No active users found",
                "report_id": report_id,
            }
        
        stats = {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "users_processed": 0,
            "reports_generated": 0,
            "emails_sent": 0,
            "errors": [],
        }
        
        for user in users:
            try:
                # Skip if user doesn't have a profile or email
                if not hasattr(user, 'profile') or not user.email:
                    stats["errors"].append(f"User {user.id} has no profile or email")
                    continue
                
                # Get user's time entries for the week
                time_entries = TimeEntry.objects.filter(
                    user=user,
                    start_time__gte=start_date,
                    end_time__lt=end_date,
                    is_billable=True,
                ).select_related('project', 'project__client')
                
                # Skip if no time entries
                if not time_entries.exists():
                    logger.info(f"No time entries found for user {user.id} in the specified period")
                    stats["users_processed"] += 1
                    continue
                
                # Generate report data
                report_data = {
                    "user": user,
                    "start_date": start_date,
                    "end_date": end_date,
                    "time_entries": time_entries,
                    "total_hours": time_entries.aggregate(total=Sum('duration'))['total'] or 0,
                    "projects": {},
                    "clients": {},
                }
                
                # Group by project and client
                for entry in time_entries:
                    # Group by project
                    if entry.project_id not in report_data["projects"]:
                        report_data["projects"][entry.project_id] = {
                            "project": entry.project,
                            "entries": [],
                            "total_hours": 0,
                        }
                    
                    report_data["projects"][entry.project_id]["entries"].append(entry)
                    report_data["projects"][entry.project_id]["total_hours"] += entry.duration
                    
                    # Group by client
                    if entry.project.client_id not in report_data["clients"]:
                        report_data["clients"][entry.project.client_id] = {
                            "client": entry.project.client,
                            "total_hours": 0,
                            "projects": {},
                        }
                    
                    if entry.project_id not in report_data["clients"][entry.project.client_id]["projects"]:
                        report_data["clients"][entry.project.client_id]["projects"][entry.project_id] = {
                            "project": entry.project,
                            "total_hours": 0,
                        }
                    
                    report_data["clients"][entry.project.client_id]["total_hours"] += entry.duration
                    report_data["clients"][entry.project.client_id]["projects"][entry.project_id]["total_hours"] += entry.duration
                
                # Render HTML report
                html_content = render_to_string(
                    'reports/weekly_timesheet.html',
                    {"report": report_data, "SITE_NAME": getattr(settings, 'SITE_NAME', 'Time Tracking')}
                )
                
                # Convert to PDF
                pdf_file = io.BytesIO()
                HTML(string=html_content, base_url=settings.BASE_DIR).write_pdf(pdf_file)
                pdf_file.seek(0)
                
                # Save to temporary file
                with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp_file:
                    tmp_file.write(pdf_file.read())
                    tmp_file_path = tmp_file.name
                
                # Prepare email context
                email_context = {
                    "user": user,
                    "start_date": start_date,
                    "end_date": end_date - timedelta(seconds=1),  # End of previous day
                    "total_hours": report_data["total_hours"],
                    "project_count": len(report_data["projects"]),
                    "client_count": len(report_data["clients"]),
                    "site_name": getattr(settings, 'SITE_NAME', 'Time Tracking'),
                    "site_url": getattr(settings, 'SITE_URL', 'https://example.com'),
                }
                
                # Send email with attachment
                email_result = send_email.delay(
                    subject=f"Weekly Timesheet Report: {start_date.strftime('%b %d, %Y')} - {(end_date - timedelta(seconds=1)).strftime('%b %d, %Y')}",
                    recipient_list=[user.email],
                    template_name='weekly_timesheet_report',
                    context=email_context,
                    attachments=[
                        {
                            'filename': f"weekly_timesheet_{start_date.date()}_to_{(end_date - timedelta(seconds=1)).date()}.pdf",
                            'content': open(tmp_file_path, 'rb').read(),
                            'mimetype': 'application/pdf',
                        }
                    ],
                )
                
                # Clean up temporary file
                import os
                try:
                    os.unlink(tmp_file_path)
                except Exception as e:
                    logger.warning(f"Failed to delete temporary file {tmp_file_path}: {str(e)}")
                
                stats["users_processed"] += 1
                stats["reports_generated"] += 1
                if email_result:
                    stats["emails_sent"] += 1
                
                logger.info(f"Generated weekly report for user {user.id} and sent to {user.email}")
                
            except Exception as e:
                error_msg = f"Error generating weekly report for user {user.id if user else 'unknown'}: {str(e)}"
                logger.error(error_msg, exc_info=True)
                stats["errors"].append(error_msg)
                
                # Retry for this user if needed
                if user_id:  # Only retry if processing a single user
                    try:
                        raise self.retry(exc=e, countdown=REPORT_RETRY_DELAY * (2 ** (self.request.retries or 1)))
                    except MaxRetriesExceededError:
                        logger.error(f"Max retries exceeded for user {user.id}")
        
        # Cache the result to avoid regeneration
        set_cache_value(cache_key, stats, timeout=REPORT_CACHE_TIMEOUT)
        
        return {
            "status": "completed",
            "report_id": report_id,
            **stats,
        }
        
    except Exception as e:
        error_msg = f"Error in generate_weekly_reports: {str(e)}"
        logger.error(error_msg, exc_info=True)
        
        # Retry the entire task if needed
        if not user_id:  # Only retry if not processing a specific user
            try:
                raise self.retry(exc=e, countdown=REPORT_RETRY_DELAY * (2 ** (self.request.retries or 1)))
            except MaxRetriesExceededError:
                logger.error("Max retries exceeded for generate_weekly_reports")
        
        return {
            "status": "failed",
            "report_id": report_id,
            "error": str(e),
            "users_processed": stats.get("users_processed", 0),
            "reports_generated": stats.get("reports_generated", 0),
            "emails_sent": stats.get("emails_sent", 0),
        }
        
    finally:
        # Always release the lock
        release_report_lock('weekly', report_id)


@shared_task(
    bind=True,
    max_retries=MAX_REPORT_RETRIES,
    default_retry_delay=REPORT_RETRY_DELAY,
    rate_limit='2/h',  # Max 2 reports per hour
    queue='reports',
)
def generate_client_report(
    self,
    client_id: int,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    user_id: Optional[int] = None,
    email_recipients: Optional[List[str]] = None,
) -> dict:
    """
    Generate a detailed client report with time entries, summaries, and invoices.
    
    Args:
        client_id: ID of the client
        start_date: Start date in ISO format (default: 30 days ago)
        end_date: End date in ISO format (default: now)
        user_id: Optional user ID to filter by user
        email_recipients: List of email addresses to send the report to
        
    Returns:
        dict: Report generation result
    """
    try:
        # Parse dates
        end_date_dt = timezone.now() if not end_date else timezone.datetime.fromisoformat(end_date)
        start_date_dt = (end_date_dt - timedelta(days=30)) if not start_date else timezone.datetime.fromisoformat(start_date)
        
        # Get client
        try:
            client = Client.objects.get(id=client_id, is_active=True)
        except Client.DoesNotExist:
            error_msg = f"Client {client_id} not found or inactive"
            logger.error(error_msg)
            return {"status": "failed", "error": error_msg}
        
        # Generate report ID for caching
        report_id = f'client_{client_id}_{start_date_dt.date()}_{end_date_dt.date()}'
        if user_id:
            report_id = f'{report_id}_user_{user_id}'
        
        # Check cache
        cache_key = get_cache_key('client_report', report_id)
        cached_report = cache.get(cache_key)
        if cached_report:
            logger.info(f"Using cached client report {report_id}")
            return {"status": "cached", "report": cached_report}
        
        # Get projects for this client
        projects = Project.objects.filter(client=client, is_active=True)
        
        # Get time entries
        time_entries = TimeEntry.objects.filter(
            project__client=client,
            start_time__gte=start_date_dt,
            end_time__lte=end_date_dt,
            is_billable=True,
        )
        
        if user_id:
            time_entries = time_entries.filter(user_id=user_id)
        
        time_entries = time_entries.select_related('user', 'project').order_by('start_time')
        
        # Get invoices
        invoices = Invoice.objects.filter(
            client=client,
            issue_date__gte=start_date_dt,
            issue_date__lte=end_date_dt,
        ).select_related('project').order_by('issue_date')
        
        # Calculate totals
        total_hours = time_entries.aggregate(total=Sum('duration'))['total'] or 0
        total_billable = sum(entry.billable_amount or 0 for entry in time_entries if entry.billable_amount)
        total_invoiced = sum(invoice.total_amount for invoice in invoices if invoice.status == 'paid')
        
        # Prepare report data
        report_data = {
            "client": client,
            "start_date": start_date_dt,
            "end_date": end_date_dt,
            "projects": projects,
            "time_entries": time_entries,
            "invoices": invoices,
            "total_hours": total_hours,
            "total_billable": total_billable,
            "total_invoiced": total_invoiced,
            "outstanding_balance": total_billable - total_invoiced,
            "generated_at": timezone.now(),
        }
        
        # Cache the report
        set_cache_value(cache_key, report_data, timeout=REPORT_CACHE_TIMEOUT)
        
        # Send email if recipients provided
        if email_recipients:
            try:
                # Render HTML report
                html_content = render_to_string(
                    'reports/client_report.html',
                    {"report": report_data, "SITE_NAME": getattr(settings, 'SITE_NAME', 'Time Tracking')}
                )
                
                # Convert to PDF
                pdf_file = io.BytesIO()
                HTML(string=html_content, base_url=settings.BASE_DIR).write_pdf(pdf_file)
                pdf_file.seek(0)
                
                # Save to temporary file
                with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp_file:
                    tmp_file.write(pdf_file.read())
                    tmp_file_path = tmp_file.name
                
                # Send email
                email_context = {
                    "client": client,
                    "start_date": start_date_dt,
                    "end_date": end_date_dt,
                    "total_hours": total_hours,
                    "total_billable": total_billable,
                    "total_invoiced": total_invoiced,
                    "outstanding_balance": total_billable - total_invoiced,
                    "site_name": getattr(settings, 'SITE_NAME', 'Time Tracking'),
                    "site_url": getattr(settings, 'SITE_URL', 'https://example.com'),
                }
                
                send_email.delay(
                    subject=f"Client Report: {client.name} - {start_date_dt.strftime('%b %d, %Y')} to {end_date_dt.strftime('%b %d, %Y')}",
                    recipient_list=email_recipients,
                    template_name='client_report',
                    context=email_context,
                    attachments=[
                        {
                            'filename': f"client_report_{client.slug}_{start_date_dt.date()}_to_{end_date_dt.date()}.pdf",
                            'content': open(tmp_file_path, 'rb').read(),
                            'mimetype': 'application/pdf',
                        }
                    ],
                )
                
                # Clean up temporary file
                import os
                try:
                    os.unlink(tmp_file_path)
                except Exception as e:
                    logger.warning(f"Failed to delete temporary file {tmp_file_path}: {str(e)}")
                
                logger.info(f"Sent client report for {client.name} to {', '.join(email_recipients)}")
                
            except Exception as e:
                error_msg = f"Error sending client report email: {str(e)}"
                logger.error(error_msg, exc_info=True)
                return {"status": "partial", "report": report_data, "error": error_msg}
        
        return {"status": "completed", "report": report_data}
        
    except Exception as e:
        error_msg = f"Error generating client report: {str(e)}"
        logger.error(error_msg, exc_info=True)
        
        # Retry the task
        try:
            raise self.retry(exc=e, countdown=REPORT_RETRY_DELAY * (2 ** (self.request.retries or 1)))
        except MaxRetriesExceededError:
            logger.error("Max retries exceeded for generate_client_report")
            return {"status": "failed", "error": error_msg}


@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=300,  # 5 minutes
    queue='reports',
)
def export_time_entries(
    self,
    user_id: int,
    start_date: str,
    end_date: str,
    project_ids: Optional[List[int]] = None,
    client_ids: Optional[List[int]] = None,
    format: str = 'csv',
    email_recipient: Optional[str] = None,
) -> dict:
    """
    Export time entries to a file and optionally email it.
    
    Args:
        user_id: ID of the user requesting the export
        start_date: Start date in ISO format
        end_date: End date in ISO format
        project_ids: Optional list of project IDs to filter by
        client_ids: Optional list of client IDs to filter by
        format: Export format ('csv' or 'xlsx')
        email_recipient: Optional email address to send the export to
        
    Returns:
        dict: Export result with file path or error message
    """
    try:
        # Parse dates
        start_date_dt = timezone.datetime.fromisoformat(start_date)
        end_date_dt = timezone.datetime.fromisoformat(end_date)
        
        # Get time entries
        time_entries = TimeEntry.objects.filter(
            start_time__gte=start_date_dt,
            end_time__lte=end_date_dt,
            is_billable=True,
        )
        
        # Apply filters
        if project_ids:
            time_entries = time_entries.filter(project_id__in=project_ids)
        
        if client_ids:
            time_entries = time_entries.filter(project__client_id__in=client_ids)
        
        # Select related fields to reduce queries
        time_entries = time_entries.select_related('user', 'project', 'project__client')
        
        if not time_entries.exists():
            return {"status": "failed", "error": "No time entries found matching the criteria"}
        
        # Prepare data for export
        data = []
        for entry in time_entries:
            data.append({
                "Date": entry.start_time.strftime('%Y-%m-%d'),
                "Start Time": entry.start_time.strftime('%H:%M'),
                "End Time": entry.end_time.strftime('%H:%M'),
                "Duration (hours)": round(entry.duration / 3600, 2),
                "Client": entry.project.client.name if entry.project and entry.project.client else "",
                "Project": entry.project.name if entry.project else "",
                "Task": entry.task or "",
                "Description": entry.description or "",
                "User": f"{entry.user.get_full_name()}" if entry.user.get_full_name() else entry.user.username,
                "Billable": "Yes" if entry.is_billable else "No",
                "Billable Amount": f"${entry.billable_amount:.2f}" if entry.billable_amount else "",
                "Billable Rate": f"${entry.billable_rate:.2f}/h" if entry.billable_rate else "",
                "Status": entry.status,
                "Tags": ", ".join(tag.name for tag in entry.tags.all()) if hasattr(entry, 'tags') else "",
            })
        
        # Create export file
        if format == 'csv':
            output = io.StringIO()
            writer = csv.DictWriter(output, fieldnames=data[0].keys() if data else [])
            writer.writeheader()
            writer.writerows(data)
            file_content = output.getvalue().encode('utf-8')
            file_ext = 'csv'
            mime_type = 'text/csv'
        else:  # xlsx
            output = io.BytesIO()
            df = pd.DataFrame(data)
            df.to_excel(output, index=False, engine='openpyxl')
            file_content = output.getvalue()
            file_ext = 'xlsx'
            mime_type = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        
        # Generate filename
        filename = f"time_entries_{start_date_dt.date()}_to_{end_date_dt.date()}.{file_ext}"
        
        # Save to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=f'.{file_ext}') as tmp_file:
            tmp_file.write(file_content)
            tmp_file_path = tmp_file.name
        
        # If email recipient provided, send the file via email
        if email_recipient:
            try:
                send_email.delay(
                    subject=f"Time Entries Export: {start_date_dt.date()} to {end_date_dt.date()}",
                    recipient_list=[email_recipient],
                    template_name='time_entries_export',
                    context={
                        "start_date": start_date_dt,
                        "end_date": end_date_dt,
                        "entry_count": len(data),
                        "format": format.upper(),
                        "site_name": getattr(settings, 'SITE_NAME', 'Time Tracking'),
                    },
                    attachments=[
                        {
                            'filename': filename,
                            'content': open(tmp_file_path, 'rb').read(),
                            'mimetype': mime_type,
                        }
                    ],
                )
                
                # Clean up temporary file
                import os
                try:
                    os.unlink(tmp_file_path)
                except Exception as e:
                    logger.warning(f"Failed to delete temporary file {tmp_file_path}: {str(e)}")
                
                return {
                    "status": "completed",
                    "message": f"Export completed and sent to {email_recipient}",
                    "entry_count": len(data),
                    "format": format,
                }
                
            except Exception as e:
                error_msg = f"Error sending export email: {str(e)}"
                logger.error(error_msg, exc_info=True)
                return {"status": "partial", "file_path": tmp_file_path, "error": error_msg}
        
        # If no email recipient, return the file path
        return {
            "status": "completed",
            "file_path": tmp_file_path,
            "entry_count": len(data),
            "format": format,
        }
        
    except Exception as e:
        error_msg = f"Error exporting time entries: {str(e)}"
        logger.error(error_msg, exc_info=True)
        
        # Retry the task
        try:
            raise self.retry(exc=e, countdown=300 * (2 ** (self.request.retries or 1)))
        except MaxRetriesExceededError:
            logger.error("Max retries exceeded for export_time_entries")
            return {"status": "failed", "error": error_msg}
        
    finally:
        # Clean up any remaining temporary files
        if 'tmp_file_path' in locals() and os.path.exists(tmp_file_path):
            try:
                os.unlink(tmp_file_path)
            except Exception as e:
                logger.warning(f"Failed to clean up temporary file {tmp_file_path}: {str(e)}")
