"""
Test fixtures for accounts app.
Provides factory functions and test data for consistent testing.
"""

from django.contrib.auth import get_user_model
from accounts.models import FreelancerProfile, ClientProfile
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
import io

User = get_user_model()


class UserFactory:
    """Factory for creating test users"""
    
    @staticmethod
    def create_freelancer(username="testfreelancer", email="freelancer@test.com", **kwargs):
        """Create a freelancer user with default values"""
        defaults = {
            'password': 'SecureTestPass123!',
            'role': 'freelancer',
            'first_name': 'Test',
            'last_name': 'Freelancer',
            'is_verified': False
        }
        defaults.update(kwargs)
        return User.objects.create_user(username=username, email=email, **defaults)
    
    @staticmethod  
    def create_client(username="testclient", email="client@test.com", **kwargs):
        """Create a client user with default values"""
        defaults = {
            'password': 'SecureTestPass123!',
            'role': 'client',
            'first_name': 'Test',
            'last_name': 'Client',
            'is_verified': False
        }
        defaults.update(kwargs)
        return User.objects.create_user(username=username, email=email, **defaults)
    
    @staticmethod
    def create_superuser(username="admin", email="admin@test.com", **kwargs):
        """Create a superuser with default values"""
        defaults = {
            'password': 'SecureAdminPass123!'
        }
        defaults.update(kwargs)
        return User.objects.create_superuser(username=username, email=email, **defaults)


class ProfileFactory:
    """Factory for creating test profiles"""
    
    @staticmethod
    def create_freelancer_profile(user, **kwargs):
        """Create a freelancer profile with default values"""
        defaults = {
            'business_name': 'Test Freelance Business',
            'website': 'https://test-freelancer.com',
            'bio': 'Experienced freelancer specializing in web development.',
            'city': 'Cape Town',
            'country': 'South Africa',
            'hourly_rate': 75.00,
            'skills': 'Python, Django, JavaScript, React'
        }
        defaults.update(kwargs)
        return FreelancerProfile.objects.create(user=user, **defaults)
    
    @staticmethod
    def create_client_profile(user, **kwargs):
        """Create a client profile with default values"""
        defaults = {
            'company_name': 'Test Company Ltd',
            'company_registration_number': 'REG123456',
            'industry': 'Technology',
            'website': 'https://test-company.com',
            'company_description': 'Leading technology company providing innovative solutions.',
            'billing_city': 'Johannesburg',
            'billing_province': 'Gauteng',
            'contact_person': 'John Manager',
            'contact_title': 'Project Manager'
        }
        defaults.update(kwargs)
        return ClientProfile.objects.create(user=user, **defaults)


class TestDataMixin:
    """Mixin providing test data constants"""
    
    # Valid form data templates
    VALID_REGISTRATION_DATA = {
        'username': 'newuser',
        'email': 'newuser@example.com',
        'first_name': 'New',
        'last_name': 'User',
        'password1': 'SecureNewPass123!',
        'password2': 'SecureNewPass123!',
        'role': 'freelancer'
    }
    
    VALID_LOGIN_DATA = {
        'username': 'testuser',
        'password': 'SecureTestPass123!'
    }
    
    VALID_FREELANCER_PROFILE_DATA = {
        'business_name': 'Freelance Business',
        'website': 'https://business.com',
        'bio': 'Professional freelancer',
        'city': 'Cape Town',
        'country': 'South Africa',
        'hourly_rate': 50.00,
        'skills': 'Python, Django'
    }
    
    VALID_CLIENT_PROFILE_DATA = {
        'company_name': 'Client Company',
        'industry': 'Technology',
        'website': 'https://client.com',
        'company_description': 'Tech company',
        'billing_city': 'Johannesburg',
        'contact_person': 'Contact Name'
    }
    
    # Invalid data for testing validation
    INVALID_EMAIL_DATA = {
        'email': 'not-an-email'
    }
    
    WEAK_PASSWORD_DATA = {
        'password1': '123',
        'password2': '123'
    }
    
    MISMATCHED_PASSWORD_DATA = {
        'password1': 'Password123!',
        'password2': 'DifferentPassword123!'
    }


class ImageTestMixin:
    """Mixin for handling image uploads in tests"""
    
    @staticmethod
    def create_test_image(name='test.jpg', size=(100, 100), format='JPEG'):
        """Create a test image file for upload testing"""
        image = Image.new('RGB', size, color='red')
        image_file = io.BytesIO()
        image.save(image_file, format=format)
        image_file.seek(0)
        
        return SimpleUploadedFile(
            name=name,
            content=image_file.getvalue(),
            content_type=f'image/{format.lower()}'
        )
    
    @staticmethod
    def create_oversized_image(name='large.jpg'):
        """Create an oversized test image for validation testing"""
        # Create 5MB image (over the 2MB limit)
        image = Image.new('RGB', (2000, 2000), color='blue')
        image_file = io.BytesIO()
        image.save(image_file, format='JPEG', quality=100)
        image_file.seek(0)
        
        return SimpleUploadedFile(
            name=name,
            content=image_file.getvalue(),
            content_type='image/jpeg'
        )
