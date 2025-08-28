from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project, FreelancerRequest, Role


User = get_user_model()


class AcceptRequestViewTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(username='client', password='pass', role='client')
        self.client_profile = ClientProfile.objects.create(
            user=self.client_user, company_name='Co', billing_city='City', billing_province='Prov'
        )
        self.project = Project.objects.create(title='P', client=self.client_profile)

        self.freelancer_user = User.objects.create_user(username='free', password='pass', role='freelancer')
        self.freelancer_profile = FreelancerProfile.objects.create(user=self.freelancer_user)
        self.request_obj = FreelancerRequest.objects.create(
            project=self.project,
            freelancer=self.freelancer_profile,
            message='Please',
            status='PENDING',
            expires_at=timezone.now() + timezone.timedelta(days=3),
        )

    def test_client_can_accept_request(self):
        self.client.login(username='client', password='pass')
        url = reverse('projects:accept_request', kwargs={'pk': self.request_obj.pk})
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        self.request_obj.refresh_from_db()
        self.assertEqual(self.request_obj.status, 'APPROVED')
        self.assertTrue(Role.objects.filter(project=self.project, freelancer=self.freelancer_profile).exists())


