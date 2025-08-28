from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project, Invitation, Role


User = get_user_model()


class InvitationDecisionTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(username='client', password='pass', role='client')
        self.client_profile = ClientProfile.objects.create(
            user=self.client_user, company_name='Co', billing_city='City', billing_province='Prov'
        )
        self.project = Project.objects.create(title='P', client=self.client_profile)

        self.freelancer_user = User.objects.create_user(username='free', password='pass', role='freelancer')
        self.freelancer_profile = FreelancerProfile.objects.create(user=self.freelancer_user)
        self.invitation = Invitation.objects.create(
            project=self.project,
            client=self.client_profile,
            freelancer=self.freelancer_profile,
            token='tok',
            status='PENDING',
            expires_at=timezone.now() + timezone.timedelta(days=3),
        )

    def test_freelancer_can_accept_invitation(self):
        self.client.login(username='free', password='pass')
        url = reverse('projects:accept_invitation', kwargs={'pk': self.invitation.pk})
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        self.invitation.refresh_from_db()
        self.assertEqual(self.invitation.status, 'ACCEPTED')
        self.assertTrue(Role.objects.filter(project=self.project, freelancer=self.freelancer_profile).exists())

    def test_freelancer_can_decline_invitation(self):
        self.invitation.status = 'PENDING'
        self.invitation.save()
        self.client.login(username='free', password='pass')
        url = reverse('projects:decline_invitation', kwargs={'pk': self.invitation.pk})
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        self.invitation.refresh_from_db()
        self.assertEqual(self.invitation.status, 'DECLINED')


