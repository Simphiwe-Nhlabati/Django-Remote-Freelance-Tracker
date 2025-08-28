from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project, FreelancerRequest, Role


User = get_user_model()


class FreelancerRequestCreateViewTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(username='client', password='pass', role='client')
        self.client_profile = ClientProfile.objects.create(
            user=self.client_user, company_name='Co', billing_city='City', billing_province='Prov'
        )
        self.project = Project.objects.create(title='P', client=self.client_profile)

        self.freelancer_user = User.objects.create_user(username='free', password='pass', role='freelancer')
        self.freelancer_profile = FreelancerProfile.objects.create(user=self.freelancer_user)

    def test_freelancer_can_create_request(self):
        self.client.login(username='free', password='pass')
        url = reverse('projects:request_create', kwargs={'project_id': self.project.pk})
        response = self.client.post(url, data={'message': 'I want in'})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(FreelancerRequest.objects.filter(project=self.project, freelancer=self.freelancer_profile).exists())

    def test_freelancer_cannot_duplicate_request(self):
        FreelancerRequest.objects.create(
            project=self.project,
            freelancer=self.freelancer_profile,
            message='old',
            status='PENDING',
            expires_at=timezone.now() + timezone.timedelta(days=3),
        )
        self.client.login(username='free', password='pass')
        url = reverse('projects:request_create', kwargs={'project_id': self.project.pk})
        response = self.client.post(url, data={'message': 'dup'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            FreelancerRequest.objects.filter(project=self.project, freelancer=self.freelancer_profile).count(),
            1,
        )


