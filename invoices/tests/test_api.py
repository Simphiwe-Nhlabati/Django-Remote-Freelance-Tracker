from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model
from invoices.models import Invoice, InvoiceItem, Payment
from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project
from django.utils import timezone
from decimal import Decimal

User = get_user_model()

class InvoiceAPITest(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(username='client', password='pass', role='client')
        self.freelancer_user = User.objects.create_user(username='freelancer', password='pass', role='freelancer')
        self.client_profile = ClientProfile.objects.create(user=self.client_user, company_name='TestCo', billing_city='City', billing_province='Province')
        self.freelancer_profile = FreelancerProfile.objects.create(user=self.freelancer_user)
        self.project = Project.objects.create(title='Test Project', client=self.client_profile)
        self.api = APIClient()
        self.api.force_authenticate(user=self.client_user)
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

    def test_invoice_list(self):
        resp = self.api.get('/api/invoices/')
        self.assertEqual(resp.status_code, 200)
        self.assertTrue('results' in resp.data or isinstance(resp.data, list))

    def test_invoice_create(self):
        data = {
            'issuer': self.client_user.id,
            'recipient': self.freelancer_user.id,
            'project': self.project.id,
            'issue_date': str(timezone.now().date()),
            'due_date': str(timezone.now().date()),
            'currency': 'ZAR',
            'items': [
                {'description': 'Work', 'quantity': 1, 'unit_price': '100.00', 'tax_rate': '10.00', 'discount': '0.00'}
            ]
        }
        resp = self.api.post('/api/invoices/', data, format='json')
        if resp.status_code not in [201, 200]:
            print(f'Error response: {resp.status_code} - {resp.data}')
        self.assertIn(resp.status_code, [201, 200])

    def test_invoice_send(self):
        resp = self.api.post(f'/api/invoices/{self.invoice.id}/send/')
        self.assertEqual(resp.status_code, 200)

    def test_record_payment(self):
        self.invoice.status = 'sent'
        self.invoice.save()
        data = {'amount': '100.00', 'currency': 'ZAR', 'method': 'manual'}
        resp = self.api.post(f'/api/invoices/{self.invoice.id}/record_payment/', data, format='json')
        if resp.status_code != 201:
            print(f'Payment error: {resp.status_code} - {resp.data}')
        self.assertEqual(resp.status_code, 201)

    def test_aging_report(self):
        resp = self.api.get('/api/invoices/aging_report/')
        if resp.status_code != 200:
            print(f'Aging report error: {resp.status_code} - {resp.data if hasattr(resp, "data") else "No data"}')
        self.assertEqual(resp.status_code, 200)
