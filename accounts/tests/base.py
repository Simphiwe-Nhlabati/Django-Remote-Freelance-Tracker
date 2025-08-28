"""
Base test utilities and configurations for accounts app tests.
Provides common setup, fixtures, and test utilities for better maintainability.
"""

from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from datetime import timedelta
import secrets
from hashlib import sha1
from accounts.models import FreelancerProfile, ClientProfile, ResetToken

User = get_user_model()


class BaseAccountsTestCase(TestCase):
    """
    Base test case with common setup for accounts tests.
    Provides reusable user fixtures and utility methods.
    """
    
    @classmethod
    def setUpTestData(cls):
        """Set up data for the whole TestCase"""
        cls.password = "SecureTestPass123!"
        
        # Create test users
        cls.freelancer_user = User.objects.create_user(
            username="test_freelancer",
            email="freelancer@example.com",
            password=cls.password,
            role="freelancer",
            first_name="John",
            last_name="Doe"
        )
        
        cls.client_user = User.objects.create_user(
            username="test_client", 
            email="client@example.com",
            password=cls.password,
            role="client",
            first_name="Jane",
            last_name="Smith"
        )
        
        cls.admin_user = User.objects.create_superuser(
            username="admin",
            email="admin@example.com", 
            password=cls.password
        )
    
    def setUp(self):
        """Set up each test method"""
        self.client = Client()
        # Clear cache between tests
        cache.clear()
    
    def create_freelancer_profile(self, user=None, **kwargs):
        """Utility method to create freelancer profile with defaults"""
        user = user or self.freelancer_user
        defaults = {
            'business_name': 'Test Freelance Business',
            'bio': 'Test freelancer bio',
            'hourly_rate': 50.00,
            'skills': 'Python, Django, Testing',
            'city': 'Test City',
            'country': 'Test Country'
        }
        defaults.update(kwargs)
        return FreelancerProfile.objects.create(user=user, **defaults)
    
    def create_client_profile(self, user=None, **kwargs):
        """Utility method to create client profile with defaults"""
        user = user or self.client_user
        defaults = {
            'company_name': 'Test Company',
            'company_description': 'Test company description',
            'industry': 'Technology',
            'billing_city': 'Test City',
            'contact_person': 'Contact Person'
        }
        defaults.update(kwargs)
        return ClientProfile.objects.create(user=user, **defaults)
    
    def create_reset_token(self, user=None, expired=False, used=False):
        """Utility method to create reset tokens for testing"""
        user = user or self.freelancer_user
        token = secrets.token_urlsafe(16)
        
        if expired:
            expiry_date = timezone.now() - timedelta(minutes=1)
        else:
            expiry_date = timezone.now() + timedelta(minutes=5)
            
        hashed_token = sha1(token.encode()).hexdigest()
        
        reset_token = ResetToken.objects.create(
            user=user,
            token=hashed_token,
            expiry_date=expiry_date,
            used=used
        )
        
        return reset_token, token  # Return both the model and original token
    
    def login_user(self, user=None, username=None, password=None):
        """Utility method to login users for testing"""
        if user:
            username = user.username
            password = self.password
        
        return self.client.login(username=username or "test_freelancer", 
                               password=password or self.password)


class ValidationTestMixin:
    """Mixin for common validation test methods"""
    
    def assert_form_errors(self, response, form_name, field_errors):
        """Assert specific form field errors"""
        for field, expected_error in field_errors.items():
            self.assertFormError(response, form_name, field, expected_error)
    
    def assert_user_can_access(self, url, user, expected_status=200):
        """Assert that a user can access a specific URL"""
        self.client.force_login(user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, expected_status)
    
    def assert_user_cannot_access(self, url, user, expected_redirect=None):
        """Assert that a user cannot access a specific URL"""
        if user:
            self.client.force_login(user)
        response = self.client.get(url)
        
        if expected_redirect:
            self.assertRedirects(response, expected_redirect)
        else:
            self.assertIn(response.status_code, [302, 403])


class SecurityTestMixin:
    """Mixin for security-related test methods"""
    
    def assert_requires_authentication(self, url, method='get', data=None):
        """Assert that URL requires authentication"""
        self.client.logout()
        
        if method.lower() == 'post':
            response = self.client.post(url, data or {})
        else:
            response = self.client.get(url)
            
        # Should redirect to login
        self.assertEqual(response.status_code, 302)
    
    def assert_requires_role(self, url, required_role, method='get', data=None):
        """Assert that URL requires specific role"""
        # Test with wrong role
        wrong_role_user = self.client_user if required_role == 'freelancer' else self.freelancer_user
        self.client.force_login(wrong_role_user)
        
        if method.lower() == 'post':
            response = self.client.post(url, data or {})
        else:
            response = self.client.get(url)
            
        # Should deny permission
        self.assertIn(response.status_code, [302, 403])
