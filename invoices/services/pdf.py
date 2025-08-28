import logging
import os
from django.conf import settings
from django.template.loader import render_to_string
from django.core.files.base import ContentFile
from .numbering import get_invoice_pdf_filename

# Configure logger
logger = logging.getLogger(__name__)


def generate_invoice_pdf(invoice):
    """
    Generate a PDF for the given invoice using WeasyPrint, save to FileField, and return path.
    If WeasyPrint is not available, log a warning and return gracefully.
    """
    try:
        from weasyprint import HTML, CSS  # lazy import
    except (ImportError, OSError) as exc:  # Catch both import and system-level errors
        logger.warning(
            f"Could not generate PDF for invoice {invoice.number}: WeasyPrint not available. "
            f"Please install system dependencies and the package. Error: {exc}"
        )
        return None

    try:
        context = {
            'invoice': invoice,
            'items': invoice.items.all(),
            'issuer': invoice.issuer,
            'recipient': invoice.recipient,
            'project': invoice.project,
            'milestone': invoice.milestone,
            'payments': invoice.payments.all(),
            'subtotal': invoice.subtotal,
            'tax_total': invoice.tax_total,
            'total': invoice.total,
            'notes': invoice.notes,
        }
        html_string = render_to_string('invoices/pdf_invoice.html', context)
        
        # Ensure static paths are correctly handled
        css_path = os.path.join(settings.BASE_DIR, 'static', 'invoices', 'pdf.css')
        if not os.path.exists(css_path):
            logger.error(f"PDF CSS file not found at {css_path}")
            return None

        # Generate PDF
        pdf_file = HTML(string=html_string, base_url=settings.BASE_DIR).write_pdf(stylesheets=[CSS(filename=css_path)])
        filename = get_invoice_pdf_filename(invoice)
        
        # Save the generated PDF to the invoice model
        invoice.pdf.save(filename, ContentFile(pdf_file), save=True)
        return invoice.pdf.path

    except Exception as e:
        logger.error(f"Error generating PDF for invoice {invoice.number}: {e}")
        return None
