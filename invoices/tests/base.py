"""
Base test utilities and configurations for invoices app tests.
Provides common setup, fixtures, and test utilities for better maintainability.
"""

from django.test import TestCase, TransactionTestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from decimal import Decimal
from rest_framework.test import APITestCase, APIClient
import uuid
from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project
from invoices.models import (
    Invoice, InvoiceItem, Payment, ExchangeRate, 
    InvoiceHistory, InvoiceSequence, InvoiceReminderSchedule
)

User = get_user_model()


class BaseInvoiceTestCase(TestCase):
    """
    Base test case with common setup for invoice tests.
    Provides reusable user fixtures and utility methods.
    """
    
    @classmethod
    def setUpTestData(cls):
        """Set up data for the whole TestCase"""
        cls.password = "SecureTestPass123!"
        
        # Create test users
        cls.client_user = User.objects.create_user(
            username="test_client",
            email="client@example.com",
            password=cls.password,
            role="client",
            first_name="Test",
            last_name="Client"
        )
        
        cls.freelancer_user = User.objects.create_user(
            username="test_freelancer", 
            email="freelancer@example.com",
            password=cls.password,
            role="freelancer",
            first_name="Test",
            last_name="Freelancer"
        )
        
        cls.admin_user = User.objects.create_superuser(
            username="admin",
            email="admin@example.com", 
            password=cls.password
        )
        
        # Create profiles
        cls.client_profile = ClientProfile.objects.create(
            user=cls.client_user, 
            company_name='Test Company',
            billing_city='Test City',
            billing_province='Test Province'
        )
        
        cls.freelancer_profile = FreelancerProfile.objects.create(
            user=cls.freelancer_user
        )
        
        # Add another user for testing different scenarios
        cls.other_user = User.objects.create_user(
            username="other_test_user",
            email="other@example.com",
            password=cls.password,
            role="client",
            first_name="Other",
            last_name="User"
        )
    
    def setUp(self):
        """Set up each test method"""
        # Create project for each test
        self.project = Project.objects.create(
            title='Test Project',
            client=self.client_profile
        )
    
    def create_invoice(self, **kwargs):
        """Utility method to create invoice with defaults"""
        # Generate unique invoice number using uuid
        unique_suffix = str(uuid.uuid4())[:8]
        defaults = {
            'number': f'INV-{timezone.now().strftime("%Y%m%d")}-{unique_suffix}',
            'issuer': self.client_user,
            'recipient': self.freelancer_user,
            'project': self.project,
            'issue_date': timezone.now().date(),
            'due_date': timezone.now().date(),
            'status': 'draft',
            'currency': 'ZAR',
        }
        defaults.update(kwargs)
        return Invoice.objects.create(**defaults)
    
    def create_invoice_item(self, invoice=None, **kwargs):
        """Utility method to create invoice item with defaults"""
        if invoice is None:
            invoice = self.create_invoice()
        defaults = {
            'description': 'Test Work',
            'quantity': Decimal('1.00'),
            'unit_price': Decimal('100.00'),
            'tax_rate': Decimal('15.00'),
            'discount': Decimal('0.00')
        }
        defaults.update(kwargs)
        return InvoiceItem.objects.create(invoice=invoice, **defaults)
    
    def create_payment(self, invoice=None, **kwargs):
        """Utility method to create payment with defaults"""
        if invoice is None:
            invoice = self.create_invoice()
        defaults = {
            'amount': Decimal('100.00'),
            'currency': 'ZAR',
            'method': 'manual'
        }
        defaults.update(kwargs)
        return Payment.objects.create(invoice=invoice, **defaults)
    
    def create_exchange_rate(self, **kwargs):
        """Utility method to create exchange rate with defaults"""
        defaults = {
            'base_currency': 'ZAR',
            'target_currency': 'USD',
            'rate': Decimal('0.055'),
            'source': 'test'
        }
        defaults.update(kwargs)
        return ExchangeRate.objects.create(**defaults)
    


class BaseInvoiceAPITestCase(APITestCase, BaseInvoiceTestCase):
    """
    Base API test case with authentication and common API utilities
    """
    
    def setUp(self):
        super().setUp()
        self.client = APIClient()
        self.client.force_authenticate(user=self.client_user)
    
    def authenticate_as(self, user):
        """Utility to switch authentication"""
        self.client.force_authenticate(user=user)
    
    def assert_api_error(self, response, status_code, error_key=None):
        """Assert API error response"""
        self.assertEqual(response.status_code, status_code)
        if error_key:
            self.assertIn(error_key, response.data)


class InvoiceValidationTestMixin:
    """Mixin for common invoice validation test methods"""
    
    def assert_invoice_totals(self, invoice, expected_subtotal, expected_tax, expected_total):
        """Assert invoice totals are calculated correctly"""
        self.assertEqual(invoice.subtotal, expected_subtotal)
        self.assertEqual(invoice.tax_total, expected_tax)
        self.assertEqual(invoice.total, expected_total)
    
    def assert_status_transition(self, invoice, from_status, to_status, payment_amount=None):
        """Assert invoice status transitions correctly"""
        self.assertEqual(invoice.status, from_status)
        if payment_amount:
            payment = self.create_payment(invoice=invoice, amount=payment_amount)
            invoice.apply_payment(payment_amount)
        self.assertEqual(invoice.status, to_status)


class InvoiceSecurityTestMixin:
    """Mixin for security-related test methods"""
    
    def assert_permission_denied(self, url, user, method='get', data=None):
        """Assert that URL denies permission for user"""
        self.authenticate_as(user)
        
        if method.lower() == 'post':
            response = self.client.post(url, data or {})
        elif method.lower() == 'put':
            response = self.client.put(url, data or {})
        elif method.lower() == 'patch':
            response = self.client.patch(url, data or {})
        elif method.lower() == 'delete':
            response = self.client.delete(url)
        else:
            response = self.client.get(url)
            
        self.assertIn(response.status_code, [401, 403, 404])
    
    def assert_permission_granted(self, url, user, method='get', data=None, expected_status=200):
        """Assert that URL grants permission for user"""
        self.authenticate_as(user)
        
        if method.lower() == 'post':
            response = self.client.post(url, data or {})
        elif method.lower() == 'put':
            response = self.client.put(url, data or {})
        elif method.lower() == 'patch':
            response = self.client.patch(url, data or {})
        elif method.lower() == 'delete':
            response = self.client.delete(url)
        else:
            response = self.client.get(url)
            
        self.assertEqual(response.status_code, expected_status)


class InvoiceDataTestMixin:
    """Mixin providing test data constants"""
    
    # Valid form data templates
    VALID_INVOICE_DATA = {
        'issue_date': timezone.now().date().isoformat(),
        'due_date': timezone.now().date().isoformat(),
        'currency': 'ZAR',
        'notes': 'Test invoice notes'
    }
    
    VALID_INVOICE_ITEM_DATA = {
        'description': 'Test Service',
        'quantity': '2.00',
        'unit_price': '100.00',
        'tax_rate': '15.00',
        'discount': '0.00'
    }
    
    VALID_PAYMENT_DATA = {
        'amount': '100.00',
        'currency': 'ZAR',
        'method': 'manual'
    }
    
    # Invalid data for testing validation
    INVALID_INVOICE_DATA = {
        'currency': 'INVALID',  # Not a 3-letter code
        'due_date': '2020-01-01'  # In the past
    }
    
    INVALID_PAYMENT_DATA = {
        'amount': '-100.00',  # Negative amount
        'currency': 'INVALID'
    }
