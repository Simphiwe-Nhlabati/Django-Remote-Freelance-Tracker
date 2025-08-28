"""
Comprehensive validation tests for invoices app.
Tests form validation, API serializer validation, and business rules.
"""

from django.test import TestCase
from django.core.exceptions import ValidationError
from rest_framework.test import APITestCase
from decimal import Decimal
from django.utils import timezone
from datetime import timedelta
from .base import BaseInvoiceTestCase, BaseInvoiceAPITestCase, InvoiceValidationTestMixin, InvoiceDataTestMixin


class InvoiceModelValidationTest(BaseInvoiceTestCase, InvoiceValidationTestMixin):
    """Test model-level validation"""
    
    def test_currency_code_validation(self):
        """Test that currency codes are properly validated"""
        # Valid 3-letter currency codes should work
        valid_currencies = ['USD', 'ZAR', 'EUR', 'GBP']
        for currency in valid_currencies:
            invoice = self.create_invoice(currency=currency)
            self.assertEqual(invoice.currency, currency)
        
        # Invalid currency codes should fail validation
        invalid_currencies = ['US', 'USDD', 'usd', '123', '']
        for currency in invalid_currencies:
            with self.assertRaises(ValidationError):
                invoice = self.create_invoice(currency=currency)
                invoice.full_clean()
    
    def test_invoice_number_uniqueness(self):
        """Test that invoice numbers are unique"""
        # Create first invoice
        invoice1 = self.create_invoice(number='INV-2024-001')
        
        # Attempting to create another with same number should fail
        with self.assertRaises(Exception):  # IntegrityError at DB level
            invoice2 = self.create_invoice(number='INV-2024-001')
    
    def test_date_validation(self):
        """Test date field validation"""
        today = timezone.now().date()
        
        # Valid dates
        invoice = self.create_invoice(
            issue_date=today,
            due_date=today + timedelta(days=30)
        )
        self.assertEqual(invoice.issue_date, today)
        
        # Due date before issue date should be handled by business logic
        # (not necessarily invalid at model level, but business rule)
        past_date = today - timedelta(days=30)
        invoice = self.create_invoice(
            issue_date=today,
            due_date=past_date
        )
        # This might be allowed at model level but flagged in business logic
        self.assertTrue(invoice.due_date < invoice.issue_date)
    
    def test_decimal_field_validation(self):
        """Test decimal field validation and precision"""
        invoice = self.create_invoice()
        
        # Valid decimal amounts
        item = self.create_invoice_item(
            invoice=invoice,
            quantity=Decimal('2.50'),
            unit_price=Decimal('100.99'),
            tax_rate=Decimal('15.00'),
            discount=Decimal('10.50')
        )
        
        self.assertEqual(item.quantity, Decimal('2.50'))
        self.assertEqual(item.unit_price, Decimal('100.99'))
        
        # Test calculation precision
        expected_line_total = (Decimal('2.50') * Decimal('100.99')) - Decimal('10.50')
        self.assertEqual(item.line_total, expected_line_total.quantize(Decimal('0.01')))
    
    def test_negative_amount_validation(self):
        """Test that negative amounts are properly validated"""
        invoice = self.create_invoice()
        
        # Negative quantity should be invalid at field level
        from django.db import IntegrityError
        try:
            item = self.create_invoice_item(
                invoice=invoice,
                quantity=Decimal('-1.00')
            )
            item.full_clean()
            self.fail('Expected ValidationError for negative quantity')
        except (ValidationError, IntegrityError):
            pass  # Expected
        
        # Negative unit price should be invalid at field level
        try:
            item = self.create_invoice_item(
                invoice=invoice,
                unit_price=Decimal('-100.00')
            )
            item.full_clean()
            self.fail('Expected ValidationError for negative unit price')
        except (ValidationError, IntegrityError):
            pass  # Expected
        
        # Zero values should be allowed for discount
        item = self.create_invoice_item(
            invoice=invoice,
            discount=Decimal('0.00')
        )
        self.assertEqual(item.discount, Decimal('0.00'))


class PaymentModelValidationTest(BaseInvoiceTestCase):
    """Test payment model validation"""
    
    def test_payment_amount_validation(self):
        """Test payment amount validation"""
        invoice = self.create_invoice()
        
        # Valid positive amount
        payment = self.create_payment(invoice=invoice, amount=Decimal('100.00'))
        self.assertEqual(payment.amount, Decimal('100.00'))
        
        # Zero amount should be invalid
        with self.assertRaises(ValidationError):
            payment = self.create_payment(invoice=invoice, amount=Decimal('0.00'))
            payment.full_clean()
        
        # Negative amount should be invalid
        with self.assertRaises(ValidationError):
            payment = self.create_payment(invoice=invoice, amount=Decimal('-100.00'))
            payment.full_clean()
    
    def test_payment_currency_validation(self):
        """Test payment currency validation"""
        invoice = self.create_invoice()
        
        # Valid currency
        payment = self.create_payment(invoice=invoice, currency='USD')
        self.assertEqual(payment.currency, 'USD')
        
        # Invalid currency should fail
        with self.assertRaises(ValidationError):
            payment = self.create_payment(invoice=invoice, currency='INVALID')
            payment.full_clean()


class InvoiceBusinessLogicValidationTest(BaseInvoiceTestCase, InvoiceValidationTestMixin):
    """Test business logic validation"""
    
    def test_invoice_total_calculations(self):
        """Test that invoice totals are calculated correctly"""
        invoice = self.create_invoice()
        
        # Add items with different tax rates
        item1 = self.create_invoice_item(
            invoice=invoice,
            description='Service 1',
            quantity=Decimal('2.00'),
            unit_price=Decimal('100.00'),
            tax_rate=Decimal('15.00'),
            discount=Decimal('0.00')
        )
        
        item2 = self.create_invoice_item(
            invoice=invoice,
            description='Service 2', 
            quantity=Decimal('1.00'),
            unit_price=Decimal('50.00'),
            tax_rate=Decimal('0.00'),
            discount=Decimal('5.00')
        )
        
        invoice.recalculate_totals()
        
        # Expected calculations:
        # Item 1: (2 * 100) = 200, tax = 200 * 15% = 30
        # Item 2: (1 * 50) - 5 = 45, tax = 0
        # Subtotal: 200 + 45 = 245
        # Tax total: 30 + 0 = 30
        # Total: 245 + 30 = 275
        
        self.assert_invoice_totals(
            invoice,
            expected_subtotal=Decimal('245.00'),
            expected_tax=Decimal('30.00'),
            expected_total=Decimal('275.00')
        )
    
    def test_status_transition_logic(self):
        """Test invoice status transition logic"""
        invoice = self.create_invoice()
        item = self.create_invoice_item(invoice=invoice)
        invoice.recalculate_totals()  # Total = 115.00 (100 + 15 tax)
        
        # Draft -> Sent (manual)
        self.assertEqual(invoice.status, 'draft')
        invoice.status = 'sent'
        invoice.save()
        self.assertEqual(invoice.status, 'sent')
        
        # Apply partial payment
        payment = self.create_payment(invoice=invoice, amount=Decimal('50.00'))
        invoice.apply_payment(Decimal('50.00'))
        self.assertEqual(invoice.status, 'partially_paid')
        
        # Complete payment
        payment = self.create_payment(invoice=invoice, amount=Decimal('65.00'))
        invoice.apply_payment(Decimal('65.00'))
        self.assertEqual(invoice.status, 'paid')
    
    def test_overpayment_handling(self):
        """Test how overpayments are handled"""
        invoice = self.create_invoice()
        item = self.create_invoice_item(invoice=invoice)
        invoice.recalculate_totals()  # Total = 115.00
        
        invoice.status = 'sent'
        invoice.save()
        
        # Apply overpayment
        payment = self.create_payment(invoice=invoice, amount=Decimal('200.00'))
        invoice.apply_payment(Decimal('200.00'))
        
        # Should still be marked as paid
        self.assertEqual(invoice.status, 'paid')
        
        # Total payments should exceed invoice total
        total_payments = sum(p.amount for p in invoice.payments.all())
        self.assertGreater(total_payments, invoice.total)


class InvoiceAPIValidationTest(BaseInvoiceAPITestCase, InvoiceDataTestMixin):
    """Test API-level validation through serializers"""
    
    def test_invoice_creation_validation(self):
        """Test invoice creation through API with validation"""
        # Valid invoice data
        data = {
            'issuer': self.client_user.id,
            'recipient': self.freelancer_user.id,
            'project': self.project.id,
            'issue_date': timezone.now().date().isoformat(),
            'due_date': (timezone.now().date() + timedelta(days=30)).isoformat(),
            'currency': 'ZAR',
            'items': [
                {
                    'description': 'Web Development',
                    'quantity': '10.00',
                    'unit_price': '100.00',
                    'tax_rate': '15.00',
                    'discount': '0.00'
                }
            ]
        }
        
        response = self.client.post('/api/invoices/', data, format='json')
        self.assertEqual(response.status_code, 201)
        
        # Verify calculations were performed
        invoice_data = response.data
        self.assertEqual(Decimal(invoice_data['subtotal']), Decimal('1000.00'))
        self.assertEqual(Decimal(invoice_data['tax_total']), Decimal('150.00'))
        self.assertEqual(Decimal(invoice_data['total']), Decimal('1150.00'))
    
    def test_invalid_invoice_data_rejection(self):
        """Test that invalid invoice data is rejected by API"""
        # Invalid currency
        data = self.VALID_INVOICE_DATA.copy()
        data.update({
            'issuer': self.client_user.id,
            'recipient': self.freelancer_user.id,
            'project': self.project.id,
            'currency': 'INVALID',
            'items': [self.VALID_INVOICE_ITEM_DATA]
        })
        
        response = self.client.post('/api/invoices/', data, format='json')
        self.assertEqual(response.status_code, 400)
    
    def test_payment_validation_through_api(self):
        """Test payment validation through API"""
        invoice = self.create_invoice()
        item = self.create_invoice_item(invoice=invoice)
        invoice.recalculate_totals()
        invoice.status = 'sent'
        invoice.save()
        
        # Valid payment
        data = self.VALID_PAYMENT_DATA
        response = self.client.post(f'/api/invoices/{invoice.id}/record_payment/', data, format='json')
        self.assertEqual(response.status_code, 201)
        
        # Invalid payment (negative amount)
        invalid_data = self.INVALID_PAYMENT_DATA
        response = self.client.post(f'/api/invoices/{invoice.id}/record_payment/', invalid_data, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('amount', response.data)
    
    def test_due_date_validation(self):
        """Test due date validation through API"""
        # Due date before issue date
        data = {
            'issuer': self.client_user.id,
            'recipient': self.freelancer_user.id,
            'project': self.project.id,
            'issue_date': timezone.now().date().isoformat(),
            'due_date': (timezone.now().date() - timedelta(days=1)).isoformat(),
            'currency': 'ZAR',
            'items': [self.VALID_INVOICE_ITEM_DATA]
        }
        
        response = self.client.post('/api/invoices/', data, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('due_date', response.data)


class InvoiceConstraintsTest(BaseInvoiceTestCase):
    """Test database constraints and model constraints"""
    
    def test_unique_constraints(self):
        """Test unique constraints are enforced"""
        # Invoice number uniqueness
        invoice1 = self.create_invoice(number='UNIQUE-001')
        
        with self.assertRaises(Exception):
            invoice2 = self.create_invoice(number='UNIQUE-001')
    
    def test_foreign_key_constraints(self):
        """Test foreign key relationships and constraints"""
        invoice = self.create_invoice()
        
        # Invoice should have valid issuer
        self.assertEqual(invoice.issuer, self.client_user)
        self.assertEqual(invoice.recipient, self.freelancer_user)
        self.assertEqual(invoice.project, self.project)
        
        # Invoice items should reference valid invoice
        item = self.create_invoice_item(invoice=invoice)
        self.assertEqual(item.invoice, invoice)
    
    def test_cascade_behavior(self):
        """Test cascading deletes and related model behavior"""
        invoice = self.create_invoice()
        item = self.create_invoice_item(invoice=invoice)
        payment = self.create_payment(invoice=invoice)
        
        # Verify relationships exist
        self.assertEqual(invoice.items.count(), 1)
        self.assertEqual(invoice.payments.count(), 1)
        
        # Delete invoice should cascade to items and payments
        invoice_id = invoice.id
        invoice.delete()
        
        # Items and payments should be deleted
        from invoices.models import InvoiceItem, Payment
        self.assertEqual(InvoiceItem.objects.filter(invoice_id=invoice_id).count(), 0)
        self.assertEqual(Payment.objects.filter(invoice_id=invoice_id).count(), 0)
