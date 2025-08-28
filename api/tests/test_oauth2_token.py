import base64
from django.test import TestCase
from django.contrib.auth import get_user_model
from oauth2_provider.models import Application
from django.urls import reverse

User = get_user_model()


class OAuth2PasswordGrantTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="oauthu", password="Strong!Passw0rd"
        )
        self.app = Application.objects.create(
            name="TestApp",
            client_type=Application.CLIENT_CONFIDENTIAL,
            authorization_grant_type=Application.GRANT_PASSWORD,
            redirect_uris="",
        )

    def test_password_grant(self):
        token_url = reverse("oauth2_provider:token")
        basic = base64.b64encode(
            f"{self.app.client_id}:{self.app.client_secret}".encode()
        ).decode()
        data = {
            "grant_type": "password",
            "username": "oauthu",
            "password": "Strong!Passw0rd",
            "scope": "read",
        }
        r = self.client.post(token_url, data, HTTP_AUTHORIZATION=f"Basic {basic}")
        self.assertEqual(r.status_code, 200)
        self.assertIn("access_token", r.json())
