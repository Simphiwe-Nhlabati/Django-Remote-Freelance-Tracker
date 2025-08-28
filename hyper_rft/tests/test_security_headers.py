from django.test import TestCase, Client


class SecurityHeadersTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_csp_headers_present_on_admin(self):
        r = self.client.get("/admin/login/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Content-Security-Policy", r.headers)
        csp = r.headers["Content-Security-Policy"]
        self.assertIn("default-src", csp)

    def test_common_security_headers_on_admin(self):
        r = self.client.get("/admin/login/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get("X-Frame-Options"), "DENY")
        self.assertIsNotNone(r.headers.get("X-Content-Type-Options"))
