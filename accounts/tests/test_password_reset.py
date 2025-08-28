from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core import mail
from django.utils import timezone
from accounts.models import ResetToken
from datetime import timedelta
import secrets
from hashlib import sha1

User = get_user_model()


class PasswordResetTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='OldPassword123!',
            role='freelancer'
        )
        self.reset_url = reverse('password_reset')
        
    def test_password_reset_request_with_valid_email(self):
        """Test password reset request with valid email"""
        response = self.client.post(self.reset_url, {'email': 'test@example.com'})
        self.assertEqual(response.status_code, 302)
        # Django's default password reset redirects to 'password_reset_done' after success
        self.assertRedirects(response, reverse('password_reset_done'))
        
    def test_password_reset_request_with_invalid_email(self):
        """Test password reset request with invalid email"""
        response = self.client.post(self.reset_url, {'email': 'invalid@example.com'})
        self.assertEqual(response.status_code, 302)
        # Django still redirects to 'done' page even for invalid emails (security measure)
        self.assertRedirects(response, reverse('password_reset_done'))
        
    def test_password_reset_request_with_empty_email(self):
        """Test password reset request with empty email"""
        response = self.client.post(self.reset_url, {'email': ''})
        # Empty email should show form errors, not redirect
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'This field is required')
        
    def test_reset_token_creation(self):
        """Test that reset tokens are created properly"""
        token = secrets.token_urlsafe(16)
        expiry_date = timezone.now() + timedelta(minutes=5)
        hashed_token = sha1(token.encode()).hexdigest()
        
        reset_token = ResetToken.objects.create(
            user=self.user,
            token=hashed_token,
            expiry_date=expiry_date
        )
        
        self.assertIsNotNone(reset_token)
        self.assertEqual(reset_token.user, self.user)
        self.assertFalse(reset_token.used)
        
    def test_reset_token_expiry(self):
        """Test that expired tokens are handled properly"""
        token = secrets.token_urlsafe(16)
        # Create an expired token
        expiry_date = timezone.now() - timedelta(minutes=1)
        hashed_token = sha1(token.encode()).hexdigest()
        
        reset_token = ResetToken.objects.create(
            user=self.user,
            token=hashed_token,
            expiry_date=expiry_date
        )
        
        # Check that the token is expired
        self.assertTrue(reset_token.expiry_date < timezone.now())
        
    def test_password_reset_get_request(self):
        """Test GET request to password reset page"""
        response = self.client.get(self.reset_url)
        self.assertEqual(response.status_code, 200)
        # Check for content that should be on the password reset page
        self.assertContains(response, 'Reset')
