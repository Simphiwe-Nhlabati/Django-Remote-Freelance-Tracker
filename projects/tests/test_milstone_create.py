from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.models import ClientProfile
from projects.models import Project, Milestone


User = get_user_model()


class MilestoneCreateViewTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(username='client', password='pass', role='client')
        self.client_profile = ClientProfile.objects.create(
            user=self.client_user, company_name='Co', billing_city='City', billing_province='Prov'
        )
        self.project = Project.objects.create(title='P', client=self.client_profile)

    def test_owner_can_create_milestone(self):
        self.client.login(username='client', password='pass')
        url = reverse('projects:milestone_create', kwargs={'project_id': self.project.pk})
        response = self.client.post(
            url,
            data={
                'title': 'M1',
                'description': 'd',
                'due_date': (timezone.now() + timezone.timedelta(days=3)).strftime('%Y-%m-%dT%H:%M'),
                'status': 'NOT_STARTED',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Milestone.objects.filter(project=self.project, title='M1').exists())
        self.assertRedirects(response, reverse('projects:project_detail', kwargs={'pk': self.project.pk}))


