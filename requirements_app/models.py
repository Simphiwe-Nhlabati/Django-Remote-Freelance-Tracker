from django.db import models
from django.conf import settings
from projects.models import Project
from accounts.models import FreelancerProfile
import uuid


class Requirement(models.Model):
    TYPE_CHOICES = [
        ('text', 'Text'),
        ('number', 'Number'),
        ('enum', 'Enum'),
        ('file', 'File'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='requirements_config')
    key = models.SlugField(max_length=64)
    label = models.CharField(max_length=255)
    type = models.CharField(max_length=16, choices=TYPE_CHOICES, default='text')
    constraints = models.JSONField(default=dict, blank=True)
    required = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('project', 'key')
        ordering = ['order', 'created_at']

    def __str__(self):
        return f"{self.project.title}: {self.label} ({self.type})"


class RequirementSubmission(models.Model):
    STATUS_CHOICES = [
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    requirement = models.ForeignKey(Requirement, on_delete=models.CASCADE, related_name='submissions')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='requirement_submissions')
    freelancer = models.ForeignKey(FreelancerProfile, on_delete=models.CASCADE, related_name='requirement_submissions')
    value = models.JSONField(default=dict, blank=True)
    file = models.FileField(upload_to='requirements/', blank=True, null=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='submitted')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('requirement', 'freelancer')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.requirement.label} by {self.user.username} ({self.status})"
