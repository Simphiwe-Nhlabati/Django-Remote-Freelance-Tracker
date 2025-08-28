from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project, Role, Milestone, Activity


User = get_user_model()


class ProjectDetailViewTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(username='client', password='pass', role='client')
        self.client_profile = ClientProfile.objects.create(
            user=self.client_user, company_name='Co', billing_city='City', billing_province='Prov'
        )
        self.project = Project.objects.create(title='P', client=self.client_profile)

        self.freelancer_user = User.objects.create_user(username='free', password='pass', role='freelancer')
        self.freelancer_profile = FreelancerProfile.objects.create(user=self.freelancer_user)
        Role.objects.create(project=self.project, freelancer=self.freelancer_profile, name='DEVELOPER')

        Milestone.objects.create(
            project=self.project,
            title='M1',
            description='d',
            due_date=timezone.now() + timezone.timedelta(days=2),
            status='NOT_STARTED',
        )
        Activity.objects.create(project=self.project, actor=self.client_user, action_type='PROJECT_UPDATED', description='x')

    def test_detail_context_flags(self):
        # As client owner
        self.client.login(username='client', password='pass')
        url = reverse('projects:project_detail', kwargs={'pk': self.project.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['is_client_owner'])
        self.assertFalse(response.context['is_freelancer'])

        # As freelancer member
        self.client.logout()
        self.client.login(username='free', password='pass')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context['is_client_owner'])
        self.assertTrue(response.context['is_freelancer'])


