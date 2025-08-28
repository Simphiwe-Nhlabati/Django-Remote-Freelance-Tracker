from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project, Invitation, FreelancerRequest, Role, Milestone


User = get_user_model()


class ProjectModelsTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(username='client', password='pass', role='client')
        self.client_profile = ClientProfile.objects.create(
            user=self.client_user, company_name='Co', billing_city='City', billing_province='Prov'
        )
        self.freelancer_user = User.objects.create_user(username='free', password='pass', role='freelancer')
        self.freelancer_profile = FreelancerProfile.objects.create(user=self.freelancer_user)
        self.project = Project.objects.create(title='P', client=self.client_profile)

    def test_invitation_is_expired_and_auto_fields(self):
        inv = Invitation(
            project=self.project,
            client=self.client_profile,
            freelancer=self.freelancer_profile,
            token='tok',
            expires_at=timezone.now() - timezone.timedelta(days=1),
        )
        inv.save()
        self.assertTrue(inv.is_expired())
        self.assertIsNotNone(inv.created_at)
        self.assertIsNotNone(inv.updated_at)

    def test_request_is_expired_and_unique_together(self):
        req = FreelancerRequest(
            project=self.project,
            freelancer=self.freelancer_profile,
            message='m',
            expires_at=timezone.now() - timezone.timedelta(days=1),
        )
        req.save()
        self.assertTrue(req.is_expired())
        with self.assertRaises(Exception):
            FreelancerRequest.objects.create(
                project=self.project,
                freelancer=self.freelancer_profile,
                message='dup',
                expires_at=timezone.now() + timezone.timedelta(days=1),
            )

    def test_milestone_overdue_and_ordering(self):
        m1 = Milestone.objects.create(
            project=self.project,
            title='M1',
            description='d',
            due_date=timezone.now() - timezone.timedelta(days=1),
            status='NOT_STARTED',
        )
        m1.refresh_from_db()
        self.assertEqual(m1.status, 'OVERDUE')
        m2 = Milestone.objects.create(
            project=self.project,
            title='M2',
            description='d',
            due_date=timezone.now() + timezone.timedelta(days=1),
            status='NOT_STARTED',
        )
        ordered = list(Milestone.objects.filter(project=self.project))
        self.assertEqual(ordered, [m1, m2])


