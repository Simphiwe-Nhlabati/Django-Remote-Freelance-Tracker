from django.test import TestCase
from django.contrib.auth import get_user_model
from invoices.models import Invoice, InvoiceItem
from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project
from invoices.services.pdf import generate_invoice_pdf
from django.utils import timezone
from decimal import Decimal
import os

User = get_user_model()


class PDFGenerationTest(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(username='client', password='pass', role='client')
        self.freelancer_user = User.objects.create_user(username='freelancer', password='pass', role='freelancer')
        self.client_profile = ClientProfile.objects.create(user=self.client_user, company_name='TestCo', billing_city='City', billing_province='Province')
        self.freelancer_profile = FreelancerProfile.objects.create(user=self.freelancer_user)
        self.project = Project.objects.create(title='Test Project', client=self.client_profile)
        self.invoice = Invoice.objects.create(
            number='INV-2024-000001',
            issuer=self.client_user,
            recipient=self.freelancer_user,
            project=self.project,
            issue_date=timezone.now().date(),
            due_date=timezone.now().date(),
            status='draft',
            currency='ZAR',
        )
        InvoiceItem.objects.create(invoice=self.invoice, description='Work', quantity=2, unit_price=Decimal('100.00'), tax_rate=Decimal('10.00'))

    def test_generate_pdf(self):
        path = generate_invoice_pdf(self.invoice)
        # Handle case where WeasyPrint is not available
        if path is None:
            # PDF generation was skipped due to missing dependency
            self.skipTest("WeasyPrint not available - PDF generation skipped")
        else:
            self.assertTrue(os.path.exists(path))
            self.assertTrue(self.invoice.pdf)
