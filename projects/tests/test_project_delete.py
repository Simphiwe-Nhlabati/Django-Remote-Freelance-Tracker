from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

from accounts.models import ClientProfile
from projects.models import Project


User = get_user_model()


class ProjectDeleteViewTests(TestCase):
    def setUp(self):
        self.owner_user = User.objects.create_user(username='owner', password='pass', role='client')
        self.owner_profile = ClientProfile.objects.create(
            user=self.owner_user, company_name='OwnerCo', billing_city='City', billing_province='Prov'
        )
        self.other_user = User.objects.create_user(username='other', password='pass', role='client')
        self.other_profile = ClientProfile.objects.create(
            user=self.other_user, company_name='OtherCo', billing_city='City', billing_province='Prov'
        )
        self.project = Project.objects.create(title='ToDelete', client=self.owner_profile)

    def test_owner_can_delete_project(self):
        self.client.login(username='owner', password='pass')
        url = reverse('projects:project_delete', kwargs={'pk': self.project.pk})
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('projects:project_list'))
        self.assertFalse(Project.objects.filter(pk=self.project.pk).exists())

    def test_non_owner_cannot_delete_project(self):
        self.client.login(username='other', password='pass')
        url = reverse('projects:project_delete', kwargs={'pk': self.project.pk})
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Project.objects.filter(pk=self.project.pk).exists())
        self.assertRedirects(response, reverse('projects:project_detail', kwargs={'pk': self.project.pk}))


