from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project, Role


User = get_user_model()


class ProjectListViewTests(TestCase):
    def setUp(self):
        # Client with two projects
        self.client_user = User.objects.create_user(username='client', password='pass', role='client')
        self.client_profile = ClientProfile.objects.create(
            user=self.client_user, company_name='Co', billing_city='City', billing_province='Prov'
        )
        self.p1 = Project.objects.create(title='P1', client=self.client_profile)
        self.p2 = Project.objects.create(title='P2', client=self.client_profile)

        # Freelancer that will be assigned to only p1
        self.freelancer_user = User.objects.create_user(username='free', password='pass', role='freelancer')
        self.freelancer_profile = FreelancerProfile.objects.create(user=self.freelancer_user)
        Role.objects.create(project=self.p1, freelancer=self.freelancer_profile, name='DEVELOPER')

        # Another freelancer with no roles
        self.other_free_user = User.objects.create_user(username='free2', password='pass', role='freelancer')
        self.other_free_profile = FreelancerProfile.objects.create(user=self.other_free_user)

    def test_client_sees_own_projects(self):
        self.client.force_login(self.client_user)
        url = reverse('projects:project_list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        titles = {p.title for p in response.context['projects']}
        self.assertEqual(titles, {'P1', 'P2'})

    def test_freelancer_sees_assigned_projects(self):
        self.client.force_login(self.freelancer_user)
        url = reverse('projects:project_list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        titles = [p.title for p in response.context['projects']]
        self.assertEqual(titles, ['P1'])

    def test_unassigned_freelancer_sees_no_projects(self):
        self.client.force_login(self.other_free_user)
        url = reverse('projects:project_list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['projects']), [])


