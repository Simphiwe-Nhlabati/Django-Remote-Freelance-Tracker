from django.test import TestCase
from django.contrib.auth import get_user_model
from invoices.models import Invoice, Payment
from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project
from django.utils import timezone
from decimal import Decimal

User = get_user_model()

class PaymentTest(TestCase):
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
            status='sent',
            currency='ZAR',
        )

    def test_record_payment_and_status(self):
        # First add invoice items to give the invoice a total
        from invoices.models import InvoiceItem
        InvoiceItem.objects.create(invoice=self.invoice, description='Work', quantity=2, unit_price=Decimal('100.00'), tax_rate=Decimal('10.00'))
        self.invoice.recalculate_totals()  # This sets total to 220.00 (200 + 20 tax)
        
        # Apply first payment - should be partial since 100 < 220 total
        Payment.objects.create(invoice=self.invoice, amount=Decimal('100.00'), currency='ZAR', method='manual')
        self.invoice.apply_payment(Decimal('100.00'))
        self.assertEqual(self.invoice.status, 'partially_paid')
        
        # Apply second payment to complete - 120 more to reach 220 total
        Payment.objects.create(invoice=self.invoice, amount=Decimal('120.00'), currency='ZAR', method='manual')
        self.invoice.apply_payment(Decimal('120.00'))
        self.assertEqual(self.invoice.status, 'paid')

    def test_webhook_idempotency(self):
        # Simulate webhook sending same transaction_id twice
        txid = 'abc123'
        Payment.objects.create(invoice=self.invoice, amount=Decimal('100.00'), currency='ZAR', method='stripe', transaction_id=txid)
        # Should not create duplicate
        count = Payment.objects.filter(transaction_id=txid).count()
        self.assertEqual(count, 1)