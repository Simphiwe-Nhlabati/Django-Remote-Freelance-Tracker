from django.test import TestCase
from django.contrib.auth import get_user_model
from time_tracking.models import Client, Project, UserProfile, TimeEntry
from time_tracking.services.invoicing import create_invoice_from_time_entries
from decimal import Decimal
from django.utils import timezone
import threading

User = get_user_model()

class InvoicingConcurrencyTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='freelancer', password='pass')
        self.client = Client.objects.create(name='Acme', billing_email='acme@example.com', currency='ZAR')
        self.project = Project.objects.create(client=self.client, name='Proj', default_rate=Decimal('100.00'))
        self.entries = [
            TimeEntry.objects.create(user=self.user, project=self.project, start=timezone.now(), end=timezone.now() + timezone.timedelta(hours=1), status='APPROVED')
            for _ in range(2)
        ]

    def test_concurrent_invoice_creation(self):
        results = []
        def worker():
            try:
                invoice = create_invoice_from_time_entries(self.client.id, [e.id for e in self.entries], self.user)
                results.append(invoice)
            except Exception as e:
                results.append(str(e))
        t1 = threading.Thread(target=worker)
        t2 = threading.Thread(target=worker)
        t1.start(); t2.start(); t1.join(); t2.join()
        # Only one invoice should be created, the other should error
        invoices = [r for r in results if hasattr(r, 'id')]
        self.assertEqual(len(invoices), 1)
        billed_entries = TimeEntry.objects.filter(billed=True).count()
        self.assertEqual(billed_entries, 2)
