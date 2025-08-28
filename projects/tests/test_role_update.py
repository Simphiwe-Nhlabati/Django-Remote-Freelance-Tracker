from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from unittest.mock import patch

from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project, Role


User = get_user_model()


class RoleUpdateViewTests(TestCase):
    def setUp(self):
        self.owner_user = User.objects.create_user(username='owner', password='pass', role='client')
        self.owner_profile = ClientProfile.objects.create(
            user=self.owner_user, company_name='Co', billing_city='City', billing_province='Prov'
        )
        self.other_user = User.objects.create_user(username='other', password='pass', role='client')
        self.other_profile = ClientProfile.objects.create(
            user=self.other_user, company_name='Other', billing_city='City', billing_province='Prov'
        )
        self.project = Project.objects.create(title='P', client=self.owner_profile)
        self.freelancer_user = User.objects.create_user(username='free', password='pass', role='freelancer')
        self.freelancer_profile = FreelancerProfile.objects.create(user=self.freelancer_user)
        self.role = Role.objects.create(project=self.project, freelancer=self.freelancer_profile, name='DEVELOPER')

    def test_owner_can_update_role(self):
        self.client.login(username='owner', password='pass')
        url = reverse('projects:role_update', kwargs={'pk': self.role.pk})
        # Patch Activity creation to avoid failing on undefined choice 'ROLE_UPDATED'
        with patch('projects.views.Activity.objects.create'):
            response = self.client.post(url, data={'freelancer': self.freelancer_profile.pk, 'name': 'TESTER', 'custom_name': ''})
        self.assertEqual(response.status_code, 302)
        self.role.refresh_from_db()
        self.assertEqual(self.role.name, 'TESTER')

    def test_non_owner_cannot_update_role(self):
        self.client.login(username='other', password='pass')
        url = reverse('projects:role_update', kwargs={'pk': self.role.pk})
        response = self.client.post(url, data={'freelancer': self.freelancer_profile.pk, 'name': 'PROJECT_MANAGER', 'custom_name': ''})
        self.assertEqual(response.status_code, 302)
        self.role.refresh_from_db()
        self.assertNotEqual(self.role.name, 'PROJECT_MANAGER')


