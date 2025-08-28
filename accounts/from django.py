from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from accounts.models import ClientProfile

# accounts/test_views.py

User = get_user_model()


class ClientCreateProfileViewTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.password = "TestPass123!"
        self.client_user = User.objects.create_user(
            username="client_user",
            email="client@example.com",
            password=self.password,
            role="client"
        )
        self.freelancer_user = User.objects.create_user(
            username="freelancer_user",
            email="freelancer@example.com",
            password=self.password,
            role="freelancer"
        )
        self.url = reverse('client_create_profile')
        self.dashboard_url = reverse('client_dashboard')
        self.login_url = reverse('login_user')

    def test_unauthenticated_user_redirected(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f"{self.login_url}?next={self.url}")

    def test_authenticated_client_get(self):
        self.client.login(username="client_user", password=self.password)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "form")

    def test_authenticated_client_post_valid(self):
        self.client.login(username="client_user", password=self.password)
        data = {
            'company_name': 'Client Corp',
            'website': 'http://client.com',
            'company_description': 'We are a great client.',
            'billing_city': 'Cape Town',
            'contact_person': 'John Doe'
        }
        response = self.client.post(self.url, data)
        self.assertRedirects(response, self.dashboard_url)
        self.assertTrue(ClientProfile.objects.filter(user=self.client_user).exists())
        profile = ClientProfile.objects.get(user=self.client_user)
        self.assertEqual(profile.company_name, 'Client Corp')
        self.assertEqual(profile.billing_city, 'Cape Town')

    def test_authenticated_client_post_invalid(self):
        self.client.login(username="client_user", password=self.password)
        data = {'company_name': ''}  # Assume company_name is required in form
        response = self.client.post(self.url, data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "form")
        self.assertFalse(ClientProfile.objects.filter(user=self.client_user).exists())

    def test_client_cannot_create_profile_twice(self):
        ClientProfile.objects.create(user=self.client_user, company_name="First Corp")
        self.client.login(username="client_user", password=self.password)
        response = self.client.get(self.url)
        self.assertRedirects(response, self.dashboard_url)
        response = self.client.post(self.url, {'company_name': 'Second Corp'})
        self.assertRedirects(response, self.dashboard_url)
        profile = ClientProfile.objects.get(user=self.client_user)
        self.assertEqual(profile.company_name, "First Corp")

    def test_freelancer_cannot_access_client_profile_create(self):
        self.client.login(username="freelancer_user", password=self.password)
        response = self.client.get(self.url)
        # Should redirect or show error, depending on implementation
        self.assertNotEqual(response.status_code, 200)