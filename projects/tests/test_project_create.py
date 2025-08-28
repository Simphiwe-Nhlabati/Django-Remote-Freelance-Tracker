from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth import get_user_model

from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project


User = get_user_model()


class ProjectCreateViewTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            username='client_user', password='pass', role='client'
        )
        self.client_profile = ClientProfile.objects.create(
            user=self.client_user,
            company_name='ClientCo',
            billing_city='City',
            billing_province='Province',
        )

        self.freelancer_user = User.objects.create_user(
            username='freelancer_user', password='pass', role='freelancer'
        )
        self.freelancer_profile = FreelancerProfile.objects.create(user=self.freelancer_user)

    def test_client_can_create_project(self):
        self.client.login(username='client_user', password='pass')
        url = reverse('projects:project_create')
        response = self.client.post(
            url,
            data={
                'title': 'New Project',
                'description': 'Test description',
                'status': 'ACTIVE',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('client_dashboard'))
        self.assertTrue(Project.objects.filter(title='New Project', client=self.client_profile).exists())

    def test_non_client_cannot_create_project(self):
        self.client.login(username='freelancer_user', password='pass')
        url = reverse('projects:project_create')
        response = self.client.post(
            url,
            data={
                'title': 'Should Fail',
                'description': 'x',
                'status': 'ACTIVE',
            },
        )
        # View redirects non-client to home_view
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('home_view'))
        self.assertFalse(Project.objects.filter(title='Should Fail').exists())





        