from django.test import TestCase
from django.contrib.auth import get_user_model
from time_tracking.models import Client, Project, Milestone, UserProfile, TimeEntry
from decimal import Decimal
from django.utils import timezone

User = get_user_model()

class TimeEntryModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='freelancer', password='pass')
        self.client = Client.objects.create(name='Acme', billing_email='acme@example.com', currency='ZAR')
        self.project = Project.objects.create(client=self.client, name='Proj', default_rate=Decimal('100.00'))
        self.milestone = Milestone.objects.create(project=self.project, name='MS', rate=Decimal('150.00'))
        self.profile = UserProfile.objects.create(user=self.user, hourly_rate=Decimal('80.00'))

    def test_duration_calculation(self):
        start = timezone.now()
        end = start + timezone.timedelta(hours=2)
        entry = TimeEntry.objects.create(user=self.user, project=self.project, start=start, end=end)
        self.assertEqual(entry.duration_seconds, 7200)
        self.assertEqual(entry.minutes, 120)

    def test_start_end_validation(self):
        start = timezone.now()
        end = start - timezone.timedelta(hours=1)
        with self.assertRaises(Exception):
            TimeEntry.objects.create(user=self.user, project=self.project, start=start, end=end)

    def test_rate_precedence(self):
        entry = TimeEntry(user=self.user, project=self.project, milestone=self.milestone)
        from time_tracking.services.invoicing import get_rate_for_time_entry
        self.assertEqual(get_rate_for_time_entry(entry), Decimal('150.00'))
        entry.milestone = None
        self.assertEqual(get_rate_for_time_entry(entry), Decimal('100.00'))
        entry.project = None
        entry.user = self.user
        self.assertEqual(get_rate_for_time_entry(entry), Decimal('80.00'))

    def test_audit_log_created(self):
        entry = TimeEntry.objects.create(user=self.user, project=self.project, start=timezone.now(), end=timezone.now())
        self.assertTrue(entry.history.count() > 0)
