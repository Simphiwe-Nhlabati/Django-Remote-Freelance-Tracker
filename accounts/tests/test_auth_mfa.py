from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
import pyotp
from django_otp.plugins.otp_totp.models import TOTPDevice

User = get_user_model()


class MFAFlow(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u1", password="Strong!Passw0rd")

    def test_jwt_without_mfa(self):
        # Should work before MFA is enabled
        r = self.client.post("/api/auth/token/", {
            "username": "u1",
            "password": "Strong!Passw0rd"
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.data)

    def test_mfa_flow(self):
        # setup
        self.client.force_authenticate(self.user)
        r = self.client.post("/api/auth/mfa/setup/")
        self.assertEqual(r.status_code, 200)
        device = TOTPDevice.objects.get(user=self.user, name="default")
        token = pyotp.TOTP(device.key.decode()).now()
        r = self.client.post("/api/auth/mfa/verify/", {"otp_token": token})
        self.assertEqual(r.status_code, 200)
        # login without otp now fails
        self.client.force_authenticate(None)
        r = self.client.post("/api/auth/token/", {"username": "u1", "password": "Strong!Passw0rd"})
        self.assertEqual(r.status_code, 400)
        # login with otp works
        r = self.client.post(
            "/api/auth/token/",
            {
                "username": "u1",
                "password": "Strong!Passw0rd",
                "otp_token": pyotp.TOTP(device.key.decode()).now(),
            },
        )
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.data)