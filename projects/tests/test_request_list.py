from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project, FreelancerRequest


User = get_user_model()


class FreelancerRequestListViewTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(username='client', password='pass', role='client')
        self.client_profile = ClientProfile.objects.create(
            user=self.client_user, company_name='Co', billing_city='City', billing_province='Prov'
        )
        self.freelancer_user = User.objects.create_user(username='free', password='pass', role='freelancer')
        self.freelancer_profile = FreelancerProfile.objects.create(user=self.freelancer_user)
        self.project = Project.objects.create(title='P', client=self.client_profile)

        self.req1 = FreelancerRequest.objects.create(
            project=self.project,
            freelancer=self.freelancer_profile,
            message='m1',
            status='PENDING',
            expires_at=timezone.now() + timezone.timedelta(days=3),
        )

    def test_client_sees_requests_for_own_projects(self):
        self.client.login(username='client', password='pass')
        url = reverse('projects:request_list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.req1, list(response.context['requests']))

    def test_freelancer_sees_own_requests(self):
        self.client.login(username='free', password='pass')
        url = reverse('projects:request_list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.req1, list(response.context['requests']))

    def test_project_specific_request_list_requires_ownership(self):
        self.client.login(username='client', password='pass')
        url = reverse('projects:project_requests', kwargs={'project_id': self.project.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.req1, list(response.context['requests']))


