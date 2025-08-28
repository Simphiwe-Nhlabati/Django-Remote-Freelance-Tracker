from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.models import ClientProfile
from projects.models import Project, Milestone


User = get_user_model()


class MilestoneUpdateViewTests(TestCase):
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

    def test_owner_can_update_milestone(self):
        self.client.login(username='owner', password='pass')
        url = reverse('projects:milestone_update', kwargs={'pk': self.milestone.pk})
        response = self.client.post(
            url,
            data={
                'title': 'M1-upd',
                'description': 'new',
                'due_date': (timezone.now() + timezone.timedelta(days=5)).strftime('%Y-%m-%dT%H:%M'),
                'status': 'IN_PROGRESS',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.milestone.refresh_from_db()
        self.assertEqual(self.milestone.title, 'M1-upd')

    def test_non_owner_cannot_update_milestone(self):
        self.client.login(username='other', password='pass')
        url = reverse('projects:milestone_update', kwargs={'pk': self.milestone.pk})
        response = self.client.post(
            url,
            data={
                'title': 'Hacked',
                'description': 'x',
                'due_date': (timezone.now() + timezone.timedelta(days=5)).strftime('%Y-%m-%dT%H:%M'),
                'status': 'IN_PROGRESS',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.milestone.refresh_from_db()
        self.assertNotEqual(self.milestone.title, 'Hacked')


