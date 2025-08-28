from django.db import transaction
from django.db.models import Q
from decimal import Decimal
from time_tracking.models import TimeEntry, Invoice, InvoiceLine, Client, Project, Milestone, UserProfile
from django.core.exceptions import ValidationError
from django.utils import timezone

# Optionally, import redis and implement a lock for extra safety in distributed setups
# import redis
# from django.conf import settings


def get_rate_for_time_entry(time_entry):
    """
    Rate precedence: milestone.rate > project.default_rate > user.hourly_rate
    """
    if time_entry.milestone and time_entry.milestone.rate:
        return time_entry.milestone.rate
    # Check project_id for existence before accessing project object
    if time_entry.project_id: # Check if project_id is not None
        if time_entry.project.default_rate:
            return time_entry.project.default_rate
    if hasattr(time_entry.user, 'profile') and time_entry.user.profile.hourly_rate:
        return time_entry.user.profile.hourly_rate
    raise ValidationError(f"No rate set for time entry {time_entry.id}.")


@transaction.atomic
def create_invoice_from_time_entries(client_id, time_entry_ids, created_by, currency=None, issue_date=None):
    # Optionally acquire a Redis lock here for client_id
    # r = redis.Redis.from_url(settings.REDIS_URL)
    # lock = r.lock(f"invoice_lock_{client_id}", timeout=10)
    # lock.acquire()
    client = Client.objects.select_for_update().get(pk=client_id)
    entries = list(TimeEntry.objects.select_for_update().filter(
        pk__in=time_entry_ids,
        billed=False,
        status='APPROVED',
        project__client=client
    ))
    if len(entries) != len(time_entry_ids):
        found_ids = {e.id for e in entries}
        missing = set(time_entry_ids) - found_ids
        raise ValidationError(f"Some entries are not eligible for invoicing: {missing}")
    subtotal = Decimal('0.00')
    tax_total = Decimal('0.00')
    lines = []
    for entry in entries:
        rate = get_rate_for_time_entry(entry)
        hours = Decimal(entry.duration_seconds) / Decimal(3600)
        amount = (rate * hours).quantize(Decimal('0.01'))
        tax_percent = client.tax_default or Decimal('0.00')
        tax_amount = (amount * tax_percent / Decimal('100.00')).quantize(Decimal('0.01'))
        subtotal += amount
        tax_total += tax_amount
        lines.append({
            'time_entry': entry,
            'description': entry.description,
            'quantity_hours': hours,
            'rate': rate,
            'amount': amount,
            'tax_percent': tax_percent,
        })
    total = (subtotal + tax_total).quantize(Decimal('0.01'))
    invoice = Invoice.objects.create(
        client=client,
        created_by=created_by,
        status='DRAFT',
        currency=currency or client.currency,
        subtotal=subtotal,
        tax_total=tax_total,
        total=total,
        issued_at=issue_date or timezone.now(),
    )
    for line in lines:
        InvoiceLine.objects.create(
            invoice=invoice,
            time_entry=line['time_entry'],
            description=line['description'],
            quantity_hours=line['quantity_hours'],
            rate=line['rate'],
            amount=line['amount'],
            tax_percent=line['tax_percent'],
        )
    # Mark entries as billed and associate invoice
    TimeEntry.objects.filter(pk__in=[e.id for e in entries]).update(billed=True, invoice=invoice)
    # Optionally release Redis lock here
    return invoice
