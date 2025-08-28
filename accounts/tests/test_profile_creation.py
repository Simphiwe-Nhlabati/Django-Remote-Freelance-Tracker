from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from accounts.models import FreelancerProfile, ClientProfile

User = get_user_model()


class ProfileCreationTests(TestCase):
    def setUp(self):
        self.client = Client()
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
        self.freelancer_create_url = reverse('freelancer_create_profile')
        self.client_create_url = reverse('client_create_profile')

    def test_unauthenticated_user_redirected_from_create_profile(self):
        # Unauthenticated users should be redirected to login
        response = self.client.get(self.freelancer_create_url)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('login_user'))
        response = self.client.get(self.client_create_url)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('login_user'))

    def test_freelancer_profile_creation_success(self):
        self.client.login(username="freelancer_user", password=self.password)
        data = {
            'business_name': 'Freelance Biz',
            'website': 'http://freelance.com',
            'bio': 'I am a great freelancer.',
            'city': 'Joburg',
            'country': 'South Africa',
            'hourly_rate': 50.00,
            'skills': 'Python, Django'
        }
        response = self.client.post(self.freelancer_create_url, data)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('freelancer_dashboard'))
        self.assertTrue(FreelancerProfile.objects.filter(user=self.freelancer_user).exists())
        profile = FreelancerProfile.objects.get(user=self.freelancer_user)
        self.assertEqual(profile.business_name, 'Freelance Biz')
        self.assertEqual(float(profile.hourly_rate), 50.0)

    def test_client_profile_creation_success(self):
        self.client.login(username="client_user", password=self.password)
        data = {
            'company_name': 'Client Corp',
            'website': 'http://client.com',
            'company_description': 'We are a great client.',
            'billing_city': 'Cape Town',
            'contact_person': 'John Doe'
        }
        response = self.client.post(self.client_create_url, data)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('client_dashboard'))
        self.assertTrue(ClientProfile.objects.filter(user=self.client_user).exists())
        profile = ClientProfile.objects.get(user=self.client_user)
        self.assertEqual(profile.company_name, 'Client Corp')
        self.assertEqual(profile.billing_city, 'Cape Town')

    def test_freelancer_cannot_create_profile_twice(self):
        FreelancerProfile.objects.create(user=self.freelancer_user, bio="Initial Bio")
        self.client.login(username="freelancer_user", password=self.password)
        # GET should redirect to dashboard if profile exists
        response = self.client.get(self.freelancer_create_url)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('freelancer_dashboard'))
        # POST should also redirect and not change profile
        response = self.client.post(self.freelancer_create_url, {'bio': 'New Bio'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('freelancer_dashboard'))
        profile = FreelancerProfile.objects.get(user=self.freelancer_user)
        self.assertEqual(profile.bio, "Initial Bio")

    def test_client_profile_creation_with_invalid_data(self):
        self.client.login(username="client_user", password=self.password)
        # Submit empty data
        data = {}
        response = self.client.post(self.client_create_url, data)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('client_dashboard'))
        self.assertTrue(ClientProfile.objects.filter(user=self.client_user).exists())
        profile = ClientProfile.objects.get(user=self.client_user)
        self.assertEqual(profile.company_name, '')  # Should be empty string if not required