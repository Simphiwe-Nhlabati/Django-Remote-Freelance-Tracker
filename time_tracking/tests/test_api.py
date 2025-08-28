from django.test import TestCase
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model
from time_tracking.models import Client, Project, UserProfile, TimeEntry
from accounts.models import ClientProfile # Import ClientProfile
from decimal import Decimal
from django.utils import timezone

User = get_user_model()

class TimeTrackingAPITest(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(username='client', password='pass', role='client')
        self.freelancer_user = User.objects.create_user(username='freelancer', password='pass', role='freelancer')
        self.client_profile_tt = Client.objects.create(name='Acme', billing_email='acme@example.com', currency='ZAR')
        self.client_profile_acc = ClientProfile.objects.create(user=self.client_user, company_name='Acme')
        self.project = Project.objects.create(client=self.client_profile_tt, name='Proj', default_rate=Decimal('100.00'))
        self.api = APIClient()
        self.api.force_authenticate(user=self.freelancer_user)

    def test_create_time_entry(self):
        data = {
            'user': self.freelancer_user.id,
            'project': self.project.id,
            'start': timezone.now(),
            'end': timezone.now() + timezone.timedelta(hours=1),
            'description': 'Work',
        }
        resp = self.api.post('/api/time-entries/', data, format='json')
        self.assertIn(resp.status_code, [201, 200])

    def test_submit_and_approve(self):
        entry = TimeEntry.objects.create(user=self.freelancer_user, project=self.project, start=timezone.now(), end=timezone.now() + timezone.timedelta(hours=1))
        resp = self.api.post(f'/api/time-entries/{entry.id}/submit/')
        self.assertEqual(resp.status_code, 200)
        self.api.force_authenticate(user=self.client_user)
        resp = self.api.post(f'/api/time-entries/{entry.id}/approve/')
        self.assertEqual(resp.status_code, 200)

    def test_permissions(self):
        entry = TimeEntry.objects.create(user=self.freelancer_user, project=self.project, start=timezone.now(), end=timezone.now() + timezone.timedelta(hours=1))
        self.api.force_authenticate(user=self.client_user)
        resp = self.api.post(f'/api/time-entries/{entry.id}/submit/')
        self.assertEqual(resp.status_code, 403)
