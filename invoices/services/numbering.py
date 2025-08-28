from django.conf import settings
from django.db import transaction
from datetime import date
from invoices.models import InvoiceSequence


def get_next_invoice_number(issuer):
    """
    Atomically get the next invoice number for the issuer (client or global).
    """
    year = date.today().year
    client_profile = getattr(issuer, 'client', None)
    with transaction.atomic():
        seq, created = InvoiceSequence.objects.select_for_update().get_or_create(
            client=client_profile if client_profile else None,
            year=year,
            defaults={'last_number': 0}
        )
        seq.last_number += 1
        seq.save(update_fields=['last_number'])
        fmt = getattr(settings, 'INVOICE_NUMBER_FORMAT', 'INV-{year}-{seq:06d}')
        return fmt.format(year=year, seq=seq.last_number)


def get_invoice_pdf_filename(invoice):
    return f"invoice_{invoice.number}.pdf"