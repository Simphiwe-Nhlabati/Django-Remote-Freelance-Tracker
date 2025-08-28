from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model

User = get_user_model()


class LoginViewTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.login_url = reverse('login_user')
        self.password = "TestPass123!"
        self.freelancer_user = User.objects.create_user(
            username="freelancer_user",
            email="freelancer@example.com",
            password=self.password,
            role="freelancer"
        )
        self.client_user = User.objects.create_user(
            username="client_user",
            email="client@example.com",
            password=self.password,
            role="client"
        )

    def test_successful_freelancer_login_redirects_to_freelancer_dashboard(self):
        response = self.client.post(self.login_url, {
            'username': 'freelancer_user',
            'password': self.password
        })
        self.assertRedirects(response, reverse('freelancer_dashboard'))
        self.assertTrue(self.client.session.get('_auth_user_id'))

    def test_successful_client_login_redirects_to_client_dashboard(self):
        response = self.client.post(self.login_url, {
            'username': 'client_user',
            'password': self.password
        })
        self.assertRedirects(response, reverse('client_dashboard'))
        self.assertTrue(self.client.session.get('_auth_user_id'))

    def test_login_with_invalid_credentials_fails(self):
        response = self.client.post(self.login_url, {
            'username': 'freelancer_user',
            'password': 'wrongpassword'
        })
        self.assertContains(response, 'Please enter a correct username and password. Note that both fields may be case-sensitive.')
        self.assertFalse(self.client.session.get('_auth_user_id'))

    def test_login_with_nonexistent_username_fails(self):
        response = self.client.post(self.login_url, {
            'username': 'nonexistent_user',
            'password': self.password
        })
        self.assertContains(response, 'Please enter a correct username and password. Note that both fields may be case-sensitive.')
        self.assertFalse(self.client.session.get('_auth_user_id'))
        self.assertEqual(response.status_code, 200)