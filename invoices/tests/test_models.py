from django.test import TestCase
from django.contrib.auth import get_user_model
from decimal import Decimal
from invoices.models import Invoice, InvoiceItem, Payment, ExchangeRate, InvoiceHistory, InvoiceReminderSchedule, InvoiceSequence
from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project
from django.utils import timezone

User = get_user_model()

class InvoiceModelTest(TestCase):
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

    def test_invoice_item_and_totals(self):
        item1 = InvoiceItem.objects.create(invoice=self.invoice, description='Work', quantity=2, unit_price=Decimal('100.00'), tax_rate=Decimal('10.00'))
        item2 = InvoiceItem.objects.create(invoice=self.invoice, description='Bonus', quantity=1, unit_price=Decimal('50.00'), tax_rate=Decimal('0.00'))
        self.invoice.recalculate_totals()
        self.assertEqual(self.invoice.subtotal, Decimal('250.00'))
        self.assertEqual(self.invoice.tax_total, Decimal('20.00'))
        self.assertEqual(self.invoice.total, Decimal('270.00'))

    def test_status_transitions(self):
        # First create invoice items so the invoice has a total
        InvoiceItem.objects.create(invoice=self.invoice, description='Work', quantity=2, unit_price=Decimal('100.00'), tax_rate=Decimal('10.00'))
        self.invoice.recalculate_totals()  # This sets total to 220.00 (200 + 20 tax)
        
        self.invoice.status = 'sent'
        self.invoice.save()
        
        # Apply first payment - should be partial since 100 < 220 total
        Payment.objects.create(invoice=self.invoice, amount=Decimal('100.00'), currency='ZAR', method='manual')
        self.invoice.apply_payment(Decimal('100.00'))
        self.assertEqual(self.invoice.status, 'partially_paid')
        
        # Apply second payment to complete - 120 more to reach 220 total
        Payment.objects.create(invoice=self.invoice, amount=Decimal('120.00'), currency='ZAR', method='manual')
        self.invoice.apply_payment(Decimal('120.00'))
        self.assertEqual(self.invoice.status, 'paid')

    def test_audit_logging(self):
        InvoiceHistory.objects.create(invoice=self.invoice, user=self.client_user, old_status='draft', new_status='sent', reason='Test send')
        self.assertEqual(self.invoice.history.count(), 1)

    def test_exchange_rate_conversion(self):
        ExchangeRate.objects.create(base_currency='ZAR', target_currency='EUR', rate=Decimal('0.9'))
        rate = ExchangeRate.objects.get(base_currency='ZAR', target_currency='EUR')
        self.assertEqual(rate.rate, Decimal('0.9'))

    def test_invoice_sequence(self):
        seq = InvoiceSequence.objects.create(client=self.client_profile, year=2024, last_number=1)
        self.assertEqual(seq.last_number, 1)

    def test_reminder_schedule(self):
        schedule = InvoiceReminderSchedule.objects.create(client=self.client_profile, first_reminder_days=1, second_reminder_days=3, final_reminder_days=7)
        self.assertTrue(schedule.active)