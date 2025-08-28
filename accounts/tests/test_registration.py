from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

User = get_user_model()


class RegistrationViewTests(TestCase):
    def setUp(self):
        self.url = reverse('register_user')

    def test_successful_registration_creates_user(self):
        data = {
            'username': 'testuser',
            'email': 'test@example.com',
            'first_name': 'Test',
            'last_name': 'User',
            'password1': 'ComplexPass123!',
            'password2': 'ComplexPass123!',
            'role': 'client'
        }
        response = self.client.post(self.url, data)
        self.assertEqual(User.objects.count(), 1)
        user = User.objects.get(username='testuser')
        self.assertTrue(user.check_password('ComplexPass123!'))
        self.assertRedirects(response, reverse('client_create_profile'))

    def test_registration_with_duplicate_username_fails(self):
        User.objects.create_user(username='existing', password='Pass123!')
        data = {
            'username': 'existing',
            'email': 'test@example.com',
            'first_name': 'Test',
            'last_name': 'User',
            'password1': 'ComplexPass123!',
            'password2': 'ComplexPass123!',
            'role': 'freelancer'
        }
        response = self.client.post(self.url, data)
        self.assertContains(response, 'A user with that username already exists.')
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(response.status_code, 200)

    def test_registration_with_missing_username_fails(self):
        data = {
            'username': '',
            'email': 'test@example.com',
            'first_name': 'Test',
            'last_name': 'User',
            'password1': 'ComplexPass123!',
            'password2': 'ComplexPass123!',
            'role': 'client'
        }
        response = self.client.post(self.url, data)
        self.assertContains(response, 'This field is required.')
        # self.assertEqual(User.objects.count(), 0)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 0)

    def test_password_mismatch_fails(self):
        data = {
            'username': 'mismatchuser',
            'email': 'test@example.com',
            'first_name': 'Test',
            'last_name': 'User',
            'password1': 'PasswordOne!',
            'password2': 'PasswordTwo!',
            'role': 'client'
        }
        response = self.client.post(self.url, data)
        self.assertEqual(User.objects.count(), 0)
        self.assertContains(response, 'The two password fields didn’t match.')
        self.assertEqual(response.status_code, 200)

    def test_registration_invalid_email_fails(self):
        data = {
            'username': 'invalidemail',
            'email': 'not-an-email',
            'first_name': 'Test',
            'last_name': 'User',
            'password1': 'ComplexPass123!',
            'password2': 'ComplexPass123!',
            'role': 'client'
        }
        response = self.client.post(self.url, data)
        self.assertEqual(User.objects.count(), 0)
        self.assertContains(response, 'Enter a valid email address.')
        self.assertEqual(response.status_code, 200)
        