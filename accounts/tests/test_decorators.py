from django.test import TestCase, RequestFactory
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.urls import reverse
from django.http import HttpResponse

from accounts.decorators import role_required, freelancer_required, client_required

User = get_user_model()


def dummy_view(request):
    return HttpResponse("OK")


class DecoratorTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.password = "TestPass123!"
        # Create users
        self.freelancer_user = User.objects.create_user(
            username="freelancer",
            password=self.password,
            role="freelancer"
        )
        self.client_user = User.objects.create_user(
            username="client",
            password=self.password,
            role="client"
        )
        self.other_user = User.objects.create_user(
            username="other",
            password=self.password,
            role="other"
        )

    # ---------- Tests for role_required ----------
    def test_role_required_allows_correct_role(self):
        request = self.factory.get("/")
        request.user = self.client_user
        view = role_required("client")(dummy_view)
        response = view(request)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"OK")

    def test_role_required_denies_wrong_role(self):
        request = self.factory.get("/")
        request.user = self.freelancer_user
        view = role_required("client")(dummy_view)
        with self.assertRaises(PermissionDenied):
            view(request)

    def test_role_required_redirects_unauthenticated(self):
        request = self.factory.get("/")
        request.user = AnonymousUser()
        view = role_required("client")(dummy_view)
        response = view(request)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login_user"), response.url)

    # ---------- Tests for freelancer_required ----------
    def test_freelancer_required_allows_freelancer(self):
        request = self.factory.get("/")
        request.user = self.freelancer_user
        view = freelancer_required(dummy_view)
        response = view(request)
        self.assertEqual(response.status_code, 200)

    def test_freelancer_required_redirects_non_freelancer(self):
        request = self.factory.get("/")
        request.user = self.client_user
        view = freelancer_required(dummy_view)
        with self.assertRaises(PermissionDenied):
            view(request)

    def test_freelancer_required_redirects_anonymous(self):
        request = self.factory.get("/")
        request.user = AnonymousUser()
        view = freelancer_required(dummy_view)
        response = view(request)
        self.assertEqual(response.status_code, 302)

    # ---------- Tests for client_required ----------
    def test_client_required_allows_client(self):
        request = self.factory.get("/")
        request.user = self.client_user
        view = client_required(dummy_view)
        response = view(request)
        self.assertEqual(response.status_code, 200)

    def test_client_required_redirects_non_client(self):
        request = self.factory.get("/")
        request.user = self.freelancer_user
        view = client_required(dummy_view)
        with self.assertRaises(PermissionDenied):
            view(request)

    def test_client_required_redirects_anonymous(self):
        request = self.factory.get("/")
        request.user = AnonymousUser()
        view = client_required(dummy_view)
        response = view(request)
        self.assertEqual(response.status_code, 302)
