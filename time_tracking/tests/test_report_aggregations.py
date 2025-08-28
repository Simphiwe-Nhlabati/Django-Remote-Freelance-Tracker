from django.test import TestCase
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model
from time_tracking.models import Client, Project, UserProfile, TimeEntry
from django.urls import reverse # Re-add this import
from decimal import Decimal
from django.utils import timezone
import csv
import io

User = get_user_model()

class ReportAggregationTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='freelancer', password='pass')
        self.client_profile = Client.objects.create(name='Acme', billing_email='acme@example.com', currency='ZAR')
        self.project = Project.objects.create(client=self.client_profile, name='Proj', default_rate=Decimal('100.00'))
        self.api = APIClient()
        self.api.force_authenticate(user=self.user)
        for _ in range(3):
            TimeEntry.objects.create(user=self.user, project=self.project, start=timezone.now(), end=timezone.now() + timezone.timedelta(hours=1), status='APPROVED')

    def test_report_aggregation(self):
        resp = self.api.get('/api/reports/time/?group_by=project')
        self.assertEqual(resp.status_code, 200)
        self.assertTrue('total_hours' in str(resp.data))

    def test_csv_export(self):
        # Directly use the hardcoded URL
        resp = self.api.get('/api/reports/time/?group_by=project&format=csv')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['content-type'], 'text/csv')
        content = resp.content.decode()
        reader = csv.reader(io.StringIO(content))
        rows = list(reader)
        self.assertTrue(len(rows) > 1)
