from django.contrib.auth import get_user_model
from django.db import connection
from rest_framework.test import APITestCase

User = get_user_model()


class EncryptedFieldTests(APITestCase):
    def test_sensitive_note_encrypted_at_rest(self):
        u = User.objects.create_user(
            username="encu", password="Pass!123456", sensitive_note="top secret"
        )
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT sensitive_note FROM auth_user WHERE username=%s", ["encu"]
            )
            (raw_value,) = cursor.fetchone()
        self.assertIsNotNone(raw_value)
        self.assertNotEqual(raw_value, "top secret")
        self.assertEqual(User.objects.get(username="encu").sensitive_note, "top secret")
