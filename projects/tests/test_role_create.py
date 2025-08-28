from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project, Role


User = get_user_model()


class RoleCreateViewTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(username='client', password='pass', role='client')
        self.client_profile = ClientProfile.objects.create(
            user=self.client_user, company_name='Co', billing_city='City', billing_province='Prov'
        )
        self.project = Project.objects.create(title='P', client=self.client_profile)

        self.freelancer_user = User.objects.create_user(username='free', password='pass', role='freelancer')
        self.freelancer_profile = FreelancerProfile.objects.create(user=self.freelancer_user)

    def test_owner_can_create_role(self):
        self.client.login(username='client', password='pass')
        url = reverse('projects:role_create', kwargs={'project_id': self.project.pk})
        response = self.client.post(
            url,
            data={
                'freelancer': self.freelancer_profile.pk,
                'name': 'DEVELOPER',
                'custom_name': '',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Role.objects.filter(project=self.project, freelancer=self.freelancer_profile, name='DEVELOPER').exists())
        self.assertRedirects(response, reverse('projects:project_detail', kwargs={'pk': self.project.pk}))


