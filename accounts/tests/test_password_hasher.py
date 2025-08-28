from django.conf import settings
from django.test import TestCase


class PasswordHasherConfigTests(TestCase):
    def test_argon2_is_primary(self):
        self.assertEqual(
            settings.PASSWORD_HASHERS[0],
            "django.contrib.auth.hashers.Argon2PasswordHasher",
        )
