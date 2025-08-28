from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

User = get_user_model()


class LoginThrottlingTests(APITestCase):
    def setUp(self):
        self.url = "/api/auth/token/"
        self.user = User.objects.create_user(
            username="throttle", password="Strong!Passw0rd"
        )

    def test_login_rate_limit(self):
        # Make multiple bad attempts to hit the per-IP 5/min block
        for _ in range(5):
            r = self.client.post(self.url, {"username": "throttle", "password": "wrong"})
            self.assertIn(r.status_code, [400, 401, 429])
        # The next request should be blocked (429) due to @ratelimit
        r = self.client.post(self.url, {"username": "throttle", "password": "wrong"})
        self.assertEqual(r.status_code, 429)
