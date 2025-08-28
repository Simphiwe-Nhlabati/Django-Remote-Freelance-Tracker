from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from rest_framework.test import APITestCase

User = get_user_model()


class RBACAdminOnlyTests(APITestCase):
    def setUp(self):
        self.url = "/api/auth/admin-only/"
        self.admin_group, _ = Group.objects.get_or_create(name="admin")
        self.user = User.objects.create_user(
            username="uuser", password="UserPass!123"
        )
        self.admin = User.objects.create_user(
            username="aadmin", password="AdminPass!123"
        )
        self.admin.groups.add(self.admin_group)

    def test_anonymous_denied(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 401)

    def test_non_admin_forbidden(self):
        self.client.force_authenticate(self.user)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 403)

    def test_admin_allowed(self):
        self.client.force_authenticate(self.admin)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data.get("detail"), "You are an admin")
