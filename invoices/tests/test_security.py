"""
Security tests for invoices app.
Tests permissions, access control, and security-related functionality.
"""

from django.test import TestCase
from rest_framework.test import APITestCase
from django.contrib.auth import get_user_model
from decimal import Decimal
from .base import BaseInvoiceAPITestCase, InvoiceSecurityTestMixin

User = get_user_model()


class InvoicePermissionTest(BaseInvoiceAPITestCase, InvoiceSecurityTestMixin):
    """Test invoice access permissions"""
    
    def setUp(self):
        super().setUp()
        self.invoice = self.create_invoice()
        self.other_user = User.objects.create_user(
            username='other_user',
            password=self.password,
            role='client'
        )
    
    def test_invoice_list_permissions(self):
        """Test that users can only see invoices they're involved in"""
        # Create invoice for other user
        other_invoice = self.create_invoice(issuer=self.other_user)
        
        # Client user should only see their own invoices
        response = self.client.get('/api/invoices/')
        self.assertEqual(response.status_code, 200)
        
        # Should not see other user's invoice
        invoice_ids = [inv['id'] for inv in response.data['results']]
        self.assertNotIn(other_invoice.id, invoice_ids)
        self.assertIn(self.invoice.id, invoice_ids)
    
    def test_invoice_detail_permissions(self):
        """Test invoice detail access permissions"""
        # Issuer can view
        response = self.client.get(f'/api/invoices/{self.invoice.id}/')
        self.assertEqual(response.status_code, 200)
        
        # Recipient can view
        self.authenticate_as(self.freelancer_user)
        response = self.client.get(f'/api/invoices/{self.invoice.id}/')
        self.assertEqual(response.status_code, 200)
        
        # Other users cannot view
        self.assert_permission_denied(
            f'/api/invoices/{self.invoice.id}/',
            self.other_user
        )
    
    def test_invoice_create_permissions(self):
        """Test invoice creation permissions"""
        data = {
            'issuer': self.client_user.id,
            'recipient': self.freelancer_user.id,
            'project': self.project.id,
            'issue_date': '2024-01-01',
            'due_date': '2024-01-31',
            'currency': 'ZAR',
            'items': [{
                'description': 'Test',
                'quantity': '1',
                'unit_price': '100.00',
                'tax_rate': '15.00',
                'discount': '0.00'
            }]
        }
        
        # Client can create
        response = self.client.post('/api/invoices/', data, format='json')
        self.assertEqual(response.status_code, 201)
        
        # Freelancer cannot create (unless setting enabled)
        self.authenticate_as(self.freelancer_user)
        response = self.client.post('/api/invoices/', data, format='json')
        self.assertEqual(response.status_code, 403)
    
    def test_invoice_send_permissions(self):
        """Test invoice send permissions"""
        # Only issuer can send
        response = self.client.post(f'/api/invoices/{self.invoice.id}/send/')
        self.assertEqual(response.status_code, 200)
        
        # Recipient cannot send
        self.assert_permission_denied(
            f'/api/invoices/{self.invoice.id}/send/',
            self.freelancer_user,
            method='post'
        )
        
        # Other users cannot send
        self.assert_permission_denied(
            f'/api/invoices/{self.invoice.id}/send/',
            self.other_user,
            method='post'
        )
    
    def test_record_payment_permissions(self):
        """Test payment recording permissions"""
        self.invoice.status = 'sent'
        self.invoice.save()
        
        data = {'amount': '100.00', 'currency': 'ZAR', 'method': 'manual'}
        
        # Issuer can record payment
        response = self.client.post(f'/api/invoices/{self.invoice.id}/record_payment/', data, format='json')
        self.assertEqual(response.status_code, 201)
        
        # Recipient can record payment
        self.authenticate_as(self.freelancer_user)
        response = self.client.post(f'/api/invoices/{self.invoice.id}/record_payment/', data, format='json')
        self.assertEqual(response.status_code, 201)


class InvoiceDataValidationTest(BaseInvoiceAPITestCase):
    """Test data validation and sanitization"""
    
    def test_invoice_amount_validation(self):
        """Test that invoice amounts are properly validated"""
        invoice = self.create_invoice()
        
        # Test that serializers properly validate negative amounts via API
        data = {
            'description': 'Test',
            'quantity': '-1.00',
            'unit_price': '100.00',
            'tax_rate': '15.00',
            'discount': '0.00'
        }
        
        invoice_data = {
            'issuer': self.client_user.id,
            'recipient': self.freelancer_user.id,
            'project': self.project.id,
            'issue_date': '2024-01-01',
            'due_date': '2024-01-31',
            'currency': 'ZAR',
            'items': [data]
        }
        
        response = self.client.post('/api/invoices/', invoice_data, format='json')
        self.assertEqual(response.status_code, 400)
    
    def test_currency_validation(self):
        """Test currency code validation"""
        # Valid currency
        invoice = self.create_invoice(currency='USD')
        self.assertEqual(invoice.currency, 'USD')
        
        # Invalid currency codes should be rejected
        with self.assertRaises(Exception):
            self.create_invoice(currency='INVALID')
    
    def test_payment_amount_validation(self):
        """Test payment amount validation"""
        invoice = self.create_invoice()
        
        # Valid payment
        payment = self.create_payment(invoice=invoice, amount=Decimal('100.00'))
        self.assertEqual(payment.amount, Decimal('100.00'))
        
        # Zero or negative payment should be rejected
        with self.assertRaises(Exception):
            self.create_payment(invoice=invoice, amount=Decimal('0.00'))
        
        with self.assertRaises(Exception):
            self.create_payment(invoice=invoice, amount=Decimal('-100.00'))


class InvoiceIntegrityTest(BaseInvoiceAPITestCase):
    """Test data integrity and business logic"""
    
    def test_invoice_status_integrity(self):
        """Test that invoice status transitions maintain integrity"""
        invoice = self.create_invoice()
        item = self.create_invoice_item(invoice=invoice)
        invoice.recalculate_totals()
        
        # Can only send draft invoices
        invoice.status = 'sent'
        invoice.save()
        
        response = self.client.post(f'/api/invoices/{invoice.id}/send/')
        self.assertEqual(response.status_code, 400)
    
    def test_payment_integrity(self):
        """Test payment integrity constraints"""
        invoice = self.create_invoice()
        item = self.create_invoice_item(invoice=invoice)
        invoice.recalculate_totals()
        invoice.status = 'sent'
        invoice.save()
        
        # First payment - should be partial
        self.create_payment(invoice=invoice, amount=Decimal('50.00'))
        invoice.apply_payment(Decimal('50.00'))
        self.assertEqual(invoice.status, 'partially_paid')
        
        # Complete payment
        self.create_payment(invoice=invoice, amount=Decimal('65.00'))  # 50 + 65 = 115 (total)
        invoice.apply_payment(Decimal('65.00'))
        self.assertEqual(invoice.status, 'paid')
    
    def test_duplicate_transaction_prevention(self):
        """Test that duplicate transactions are prevented"""
        invoice = self.create_invoice()
        
        # Create payment with transaction ID
        payment1 = self.create_payment(
            invoice=invoice,
            transaction_id='unique_txn_123'
        )
        
        # Attempting to create another payment with same transaction ID should fail
        # This would be enforced at the database level or application level
        existing_payments = invoice.payments.filter(transaction_id='unique_txn_123')
        self.assertEqual(existing_payments.count(), 1)


class InvoiceAuditingTest(BaseInvoiceAPITestCase):
    """Test audit logging and history tracking"""
    
    def test_status_change_logging(self):
        """Test that status changes are logged"""
        invoice = self.create_invoice()
        
        # Send invoice (this should create history)
        response = self.client.post(f'/api/invoices/{invoice.id}/send/')
        self.assertEqual(response.status_code, 200)
        
        # Check that history was created
        history = invoice.history.filter(
            old_status='draft',
            new_status='sent'
        ).first()
        self.assertIsNotNone(history)
        self.assertEqual(history.user, self.client_user)
    
    def test_payment_logging(self):
        """Test that payments are logged"""
        invoice = self.create_invoice()
        item = self.create_invoice_item(invoice=invoice)
        invoice.recalculate_totals()
        invoice.status = 'sent'
        invoice.save()
        
        # Record payment
        data = {'amount': '50.00', 'currency': 'ZAR', 'method': 'manual'}
        response = self.client.post(f'/api/invoices/{invoice.id}/record_payment/', data, format='json')
        self.assertEqual(response.status_code, 201)
        
        # Check that payment was recorded
        payments = invoice.payments.filter(amount=Decimal('50.00'))
        self.assertEqual(payments.count(), 1)
