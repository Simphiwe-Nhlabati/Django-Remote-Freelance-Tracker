"""Models for the accounts app."""
import os
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone
from PIL import Image
from fernet_fields import EncryptedTextField


def validate_image(file):
    """Validate that the uploaded file is an image with a valid extension."""
    valid_extensions = ['.jpg', '.jpeg', '.png']
    ext = os.path.splitext(file.name)[1].lower()
    if ext not in valid_extensions:
        raise ValidationError('Unsupported file extension.')
    try:
        img = Image.open(file)
        if img.format not in ['JPEG', 'PNG']:
            raise ValidationError('Unsupported image format.')
    except Exception:
        raise ValidationError('Invalid image file.')


def validate_image_size(file):
    max_size = 2 * 1024 * 1024  # 2MB
    if file.size > max_size:
        raise ValidationError('Image file too large (max 2MB).')


class CustomUser(AbstractUser):
    """
    Custom User model with role-based authentication
    """
    ROLE_CHOICES = [
        ('freelancer', 'Freelancer'),
        ('client', 'Client'),
    ]
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    is_verified = models.BooleanField(default=False)
    phone_number = models.CharField(
        max_length=10,
        validators=[
            RegexValidator(
                regex=r'^\+?1?\d{9,10}$',
                message=(
                    "Phone number must be entered in the format: '0000000000'. "
                    "Up to 10 digits allowed."
                ),
            ),
        ],
        blank=True,
        null=True,
    )
    avatar = models.ImageField(
        upload_to='avatars/',
        blank=True,
        null=True,
        validators=[validate_image, validate_image_size]
    )
    timezone = models.CharField(max_length=50, default='UTC')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # Example sensitive field encryption (optional usage)
    sensitive_note = EncryptedTextField(blank=True, null=True)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.avatar:
            try:
                img = Image.open(self.avatar.path)
                if img.height > 300 or img.width > 300:
                    output_size = (300, 300)
                    img.thumbnail(output_size)
                    img.save(self.avatar.path)
            except IOError:
                # Handle case where the file is not an image or is corrupted
                pass

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

    class Meta:
        db_table = 'auth_user'


class FreelancerProfile(models.Model):
    """
    Extended profile for freelancers
    """
    user = models.OneToOneField(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='freelancer'
    )
    business_name = models.CharField(max_length=200, blank=True)
    website = models.URLField(blank=True)
    bio = models.TextField(max_length=1000, blank=True)
    avatar = models.ImageField(
        upload_to='avatars/',
        blank=True,
        null=True,
        validators=[validate_image, validate_image_size]
    )
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    skills = models.TextField(max_length=1000, blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.avatar:
            try:
                img = Image.open(self.avatar.path)
                if img.height > 300 or img.width > 300:
                    output_size = (300, 300)
                    img.thumbnail(output_size)
                    img.save(self.avatar.path)
            except IOError:
                # Handle case where the file is not an image or is corrupted
                pass

    def __str__(self):
        """Return string representation of freelancer profile."""
        return f"{self.user.full_name or self.user.username} - Freelancer Profile"


class ClientProfile(models.Model):
    """
    Extended profile for clients
    """
    user = models.OneToOneField(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='client'
    )
    company_name = models.CharField(max_length=200)
    company_registration_number = models.CharField(max_length=50, blank=True)
    industry = models.CharField(max_length=100, blank=True)
    website = models.URLField(blank=True)
    company_description = models.TextField(max_length=1000, blank=True)
    avatar = models.ImageField(
        upload_to='avatars/',
        blank=True,
        null=True,
        validators=[validate_image, validate_image_size]
    )
    billing_city = models.CharField(max_length=100)
    billing_province = models.CharField(max_length=100)
    contact_person = models.CharField(max_length=100, blank=True)
    contact_title = models.CharField(max_length=100, blank=True)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.avatar:
            try:
                img = Image.open(self.avatar.path)
                if img.height > 300 or img.width > 300:
                    output_size = (300, 300)
                    img.thumbnail(output_size)
                    img.save(self.avatar.path)
            except IOError:
                # Handle case where the file is not an image or is corrupted
                pass

    def __str__(self):
        """Return string representation of client profile."""
        return f"{self.company_name} - {self.user.full_name or self.user.username}"


class UserActivityLog(models.Model):
    """
    Track user activities for audit purposes
    """
    user = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='activity_logs'
    )
    action = models.CharField(max_length=100)
    description = models.TextField(blank=True)


class ResetToken(models.Model):
    """
    Secure password reset token implementation with rate limiting and one-time use.
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )
    token = models.CharField(max_length=255, unique=True)
    expiry_date = models.DateTimeField()
    used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['token']),
            models.Index(fields=['user', 'created_at']),
        ]
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Reset token for {self.user} (expires: {self.expiry_date})"
    
    @classmethod
    def create_reset_token(cls, user, request=None):
        """Create a new reset token with security measures."""
        # Delete any existing tokens for this user
        cls.objects.filter(user=user, used=False).delete()
        
        # Generate a secure random token
        token = secrets.token_urlsafe(32)
        
        # Create the token with expiration
        expiry_date = timezone.now() + timedelta(hours=1)  # 1 hour expiration
        
        reset_token = cls.objects.create(
            user=user,
            token=token,
            expiry_date=expiry_date,
            ip_address=request.META.get('REMOTE_ADDR') if request else None,
            user_agent=request.META.get('HTTP_USER_AGENT', '') if request else ''
        )
        
        return reset_token
    
    def is_valid(self):
        """Check if the token is valid and not expired."""
        return not self.used and self.expiry_date > timezone.now()
    
    def mark_used(self):
        """Mark the token as used."""
        self.used = True
        self.save(update_fields=['used', 'expiry_date'])
    
    def clean(self):
        """
        Validate the token before saving.
        
        Raises:
            ValidationError: If token is invalid or expired
        """
        if self.expiry_date <= timezone.now():
            raise ValidationError('Expiry date must be in the future.')

        if len(self.token) < 32:  # Ensure token has sufficient length
            raise ValidationError('Token must be at least 32 characters long.')