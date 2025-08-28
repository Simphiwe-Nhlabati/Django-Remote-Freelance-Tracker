from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.models import ClientProfile, FreelancerProfile
from projects.models import Project, Invitation


User = get_user_model()


class InvitationListViewTests(TestCase):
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

    def test_client_sees_sent_invitations(self):
        self.client.login(username='client', password='pass')
        url = reverse('projects:invitation_list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn('invitations', response.context)
        self.assertEqual(list(response.context['invitations']), list(Invitation.objects.filter(client=self.client_profile)))

    def test_freelancer_sees_received_invitations(self):
        self.client.login(username='free', password='pass')
        url = reverse('projects:invitation_list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn('invitations', response.context)
        self.assertEqual(list(response.context['invitations']), list(Invitation.objects.filter(freelancer=self.freelancer_profile)))


