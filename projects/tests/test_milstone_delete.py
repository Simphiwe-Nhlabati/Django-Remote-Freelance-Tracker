from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.models import ClientProfile
from projects.models import Project, Milestone


User = get_user_model()


class MilestoneDeleteViewTests(TestCase):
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
        self.milestone = Milestone.objects.create(
            project=self.project,
            title='M1',
            description='d',
            due_date=timezone.now() + timezone.timedelta(days=2),
            status='NOT_STARTED',
        )

    def test_owner_can_delete_milestone(self):
        self.client.login(username='owner', password='pass')
        url = reverse('projects:milestone_delete', kwargs={'pk': self.milestone.pk})
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('projects:project_detail', kwargs={'pk': self.project.pk}))
        self.assertFalse(Milestone.objects.filter(pk=self.milestone.pk).exists())

    def test_non_owner_cannot_delete_milestone(self):
        self.client.login(username='other', password='pass')
        url = reverse('projects:milestone_delete', kwargs={'pk': self.milestone.pk})
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('projects:project_detail', kwargs={'pk': self.project.pk}))
        self.assertTrue(Milestone.objects.filter(pk=self.milestone.pk).exists())


