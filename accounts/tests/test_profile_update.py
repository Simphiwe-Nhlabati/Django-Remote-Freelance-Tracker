from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from accounts.models import FreelancerProfile, ClientProfile

User = get_user_model()


class ProfileUpdateTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.password = "TestPass123!"
        self.freelancer_user = User.objects.create_user(
            username="freelancer_user",
            email="freelancer@example.com",
            password=self.password,
            role="freelancer",
            first_name="Free",
            last_name="Lancer"
        )
        self.client_user = User.objects.create_user(
            username="client_user",
            email="client@example.com",
            password=self.password,
            role="client",
            first_name="Cli",
            last_name="Ent"
        )

        # Create initial profiles
        FreelancerProfile.objects.create(
            user=self.freelancer_user,
            business_name="Old Biz",
            bio="Old Bio",
            hourly_rate=25.00
        )
        ClientProfile.objects.create(
            user=self.client_user,
            company_name="Old Company",
            industry="Old Industry",
            billing_city="Old City"
        )

        self.update_profile_url = reverse('update_profile')

    def test_freelancer_profile_update_success(self):
        self.client.login(username="freelancer_user", password=self.password)
        data = {
            # User form fields
            'first_name': 'NewFree',
            'last_name': 'NewLancer',
            'email': 'freelancer@example.com',
            'phone_number': '0123456789',
            # Freelancer profile fields
            'business_name': 'New Freelance Biz',
            'website': 'http://newfreelance.com',
            'bio': 'Updated Bio for freelancer.',
            'city': 'New Joburg',
            'hourly_rate': '75.00',
            'skills': 'Python, Django, Testing'
        }
        response = self.client.post(self.update_profile_url, data)
        if response.status_code != 302:
            print("Form errors:", response.context.get('user_form').errors if response.context else "No context")
            print("Profile form errors:", response.context.get('profile_form').errors if response.context else "No context")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('profile'))
        self.freelancer_user.refresh_from_db()
        profile = self.freelancer_user.freelancer
        self.assertEqual(profile.business_name, 'New Freelance Biz')
        self.assertEqual(float(profile.hourly_rate), 75.00)
        
    def test_client_profile_update_success(self):
        self.client.login(username="client_user", password=self.password)
        data = {
            # User form fields
            'first_name': 'NewCli',
            'last_name': 'NewEnt',
            'email': 'client@example.com',
            'phone_number': '0123456789',
            # Client profile fields
            'company_name': 'New Client Corp',
            'website': 'http://newclient.com',
            'company_description': 'Updated description for client.',
            'billing_city': 'New Cape Town',
            'contact_person': 'New Contact',
            'industry': 'Technology',
            'company_registration_number': 'REG123456'
        }
        response = self.client.post(self.update_profile_url, data)
        if response.status_code != 302:
            print("Form errors:", response.context.get('user_form').errors if response.context else "No context")
            print("Profile form errors:", response.context.get('profile_form').errors if response.context else "No context")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('profile'))
        self.client_user.refresh_from_db()
        profile = self.client_user.client
        self.assertEqual(profile.company_name, 'New Client Corp')
        self.assertEqual(profile.billing_city, 'New Cape Town')
        
    def test_profile_update_invalid_data(self):
        self.client.login(username="freelancer_user", password=self.password)
        data = {
            # Include required fields but with some invalid data
            'first_name': 'NewFree',
            'last_name': 'NewLancer', 
            'email': 'invalid-email',  # Invalid email format
            'phone_number': '0123456789',
            'business_name': 'New Freelance Biz',
            'website': 'http://newfreelance.com',
            'bio': 'Updated Bio for freelancer.',
            'city': 'New Joburg',
            'hourly_rate': 'not-a-number',  # Invalid hourly rate
            'skills': 'Python, Django, Testing'
        }
        response = self.client.post(self.update_profile_url, data)
        self.assertEqual(response.status_code, 200) # Should re-render the form
        
        # Check that forms have errors
        self.assertIn('user_form', response.context)
        self.assertIn('profile_form', response.context)
        self.assertTrue(response.context['user_form'].errors.get('email'))
        self.assertTrue(response.context['profile_form'].errors.get('hourly_rate'))
        
        # Verify data was not changed
        self.freelancer_user.refresh_from_db()
        profile = self.freelancer_user.freelancer
        self.assertEqual(profile.business_name, 'Old Biz')
        self.assertEqual(float(profile.hourly_rate), 25.00)
        
    def test_unauthenticated_user_redirect(self):
        response = self.client.get(self.update_profile_url)
        # Just check that unauthenticated user gets redirected to login
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login_user'), response.url)
