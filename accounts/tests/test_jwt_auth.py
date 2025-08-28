"""Test cases for JWT authentication functionality."""
import json
from datetime import timedelta

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from accounts.models import CustomUser, ResetToken


class JWTAuthenticationTests(TestCase):
    """Test JWT authentication endpoints and functionality."""

    def setUp(self):
        """Set up test data."""
        self.client = APIClient()
        self.user_data = {
            'username': 'testuser',
            'email': 'test@example.com',
            'password': 'testpass123',
            'first_name': 'Test',
            'last_name': 'User',
            'role': 'freelancer',
        }
        self.user = CustomUser.objects.create_user(**self.user_data)
        self.token_url = reverse('token_obtain_pair')
        self.refresh_url = reverse('token_refresh')
        self.verify_url = reverse('token_verify')
        self.logout_url = reverse('logout')
    
    def test_successful_authentication(self):
        """Test successful JWT token generation."""
        response = self.client.post(
            self.token_url,
            {'username': 'testuser', 'password': 'testpass123'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        self.assertIn('user_id', response.data)
        self.assertEqual(response.data['email'], 'test@example.com')
    
    def test_invalid_credentials(self):
        """Test authentication with invalid credentials."""
        response = self.client.post(
            self.token_url,
            {'username': 'wronguser', 'password': 'wrongpass'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_token_refresh(self):
        """Test JWT token refresh."""
        # First get a token
        token_response = self.client.post(
            self.token_url,
            {'username': 'testuser', 'password': 'testpass123'},
            format='json',
        )
        refresh_token = token_response.data['refresh']

        # Now refresh it
        response = self.client.post(
            self.refresh_url,
            {'refresh': refresh_token},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
    
    def test_token_verification(self):
        """Test JWT token verification."""
        token_response = self.client.post(
            self.token_url,
            {'username': 'testuser', 'password': 'testpass123'},
            format='json',
        )
        access_token = token_response.data['access']

        response = self.client.post(
            self.verify_url,
            {'token': access_token},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_logout(self):
        """Test JWT token blacklisting on logout."""
        # Get a refresh token
        token_response = self.client.post(
            self.token_url,
            {'username': 'testuser', 'password': 'testpass123'},
            format='json',
        )
        refresh_token = token_response.data['refresh']

        # Logout
        response = self.client.post(
            self.logout_url,
            {'refresh': refresh_token},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_205_RESET_CONTENT)

        # Verify the refresh token is blacklisted
        response = self.client.post(
            self.refresh_url,
            {'refresh': refresh_token},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    @override_settings(SIMPLE_JWT={'ACCESS_TOKEN_LIFETIME': timedelta(seconds=1)})
    def test_token_expiration(self):
        """Test that tokens expire after the configured time."""
        # Get a token with very short expiration
        token_response = self.client.post(
            self.token_url,
            {'username': 'testuser', 'password': 'testpass123'},
            format='json',
        )
        access_token = token_response.data['access']

        # Wait for token to expire
        import time
        time.sleep(2)

        # Try to use the expired token
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_token}')
        response = self.client.get('/api/protected-endpoint/')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    @override_settings(
        REST_FRAMEWORK={
            'DEFAULT_THROTTLE_RATES': {
                'anon': '5/minute',
            },
        }
    )
    def test_rate_limiting(self):
        """Test rate limiting on authentication endpoints."""
        # Try to authenticate multiple times in quick succession
        for _ in range(6):  # 6th request should be rate limited
            response = self.client.post(
                self.token_url,
                {'username': 'testuser', 'password': 'wrongpass'},
                format='json',
            )

        # Should be rate limited on the 6th attempt
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


class PasswordResetTests(TestCase):
    """Test password reset functionality."""
    
    def setUp(self):
        """Set up test data."""
        self.client = APIClient()
        self.user = CustomUser.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            role='freelancer',
        )
        self.reset_request_url = reverse('password_reset')
    
    def test_password_reset_flow(self):
        """Test the complete password reset flow."""
        # Request password reset
        response = self.client.post(
            self.reset_request_url,
            {'email': 'test@example.com'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Get the reset token
        reset_token = ResetToken.objects.get(user=self.user)
        
        # Test with valid token
        reset_token = ResetToken.create_reset_token(self.user)
        response = self.client.post(
            self.reset_confirm_url,
            {
                'token': reset_token.token,
                'new_password': 'newpassword123',
                'confirm_password': 'newpassword123',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify password was changed
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('newpassword123'))

        # Verify token was marked as used
        reset_token.refresh_from_db()
        self.assertTrue(reset_token.used)
    
    def test_invalid_reset_token(self):
        """Test password reset with invalid token."""
        # Test with invalid token
        response = self.client.post(
            self.reset_confirm_url,
            {
                'token': 'invalid-token',
                'new_password': 'newpassword123',
                'confirm_password': 'newpassword123',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Test with expired token
        reset_token = ResetToken.create_reset_token(self.user)
        reset_token.expiry_date = timezone.now() - timedelta(hours=2)
        reset_token.save()
        response = self.client.post(
            self.reset_confirm_url,
            {
                'token': reset_token.token,
                'new_password': 'newpassword123',
                'confirm_password': 'newpassword123',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
