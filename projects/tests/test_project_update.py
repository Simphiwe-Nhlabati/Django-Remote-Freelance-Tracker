from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project


User = get_user_model()


class ProjectUpdateViewTests(TestCase):
    def setUp(self):
        self.owner_user = User.objects.create_user(username='owner', password='pass', role='client')
        self.owner_profile = ClientProfile.objects.create(
            user=self.owner_user, company_name='OwnerCo', billing_city='City', billing_province='Prov'
        )
        self.other_user = User.objects.create_user(username='other', password='pass', role='client')
        self.other_profile = ClientProfile.objects.create(
            user=self.other_user, company_name='OtherCo', billing_city='City', billing_province='Prov'
        )
        self.project = Project.objects.create(title='Proj', client=self.owner_profile)

    def test_owner_can_update_project(self):
        self.client.login(username='owner', password='pass')
        url = reverse('projects:project_update', kwargs={'pk': self.project.pk})
        response = self.client.post(url, data={'title': 'Updated', 'description': 'desc', 'status': 'ACTIVE'})
        self.assertEqual(response.status_code, 302)
        self.project.refresh_from_db()
        self.assertEqual(self.project.title, 'Updated')
        self.assertRedirects(response, reverse('projects:project_detail', kwargs={'pk': self.project.pk}))

    def test_non_owner_cannot_update_project(self):
        self.client.login(username='other', password='pass')
        url = reverse('projects:project_update', kwargs={'pk': self.project.pk})
        response = self.client.post(url, data={'title': 'Hacked', 'description': 'x', 'status': 'ACTIVE'})
        self.assertEqual(response.status_code, 302)
        self.project.refresh_from_db()
        self.assertNotEqual(self.project.title, 'Hacked')
        self.assertRedirects(response, reverse('projects:project_detail', kwargs={'pk': self.project.pk}))


