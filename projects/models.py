from django.db import models
from django.utils import timezone
from django.conf import settings
from accounts.models import FreelancerProfile, ClientProfile, CustomUser
import uuid


# Create your models here.
class Project(models.Model):
    STATUS_CHOICES = [
        ('DRAFT', 'Draft'),
        ('ACTIVE', 'Active'),
        ('COMPLETED', 'Completed'),
        ('ARCHIVED', 'Archived'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    client = models.ForeignKey(ClientProfile, on_delete=models.CASCADE, related_name='projects')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT')
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    start_date = models.DateField(null=True, blank=True)
    requirements = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.title} - {self.client.company_name}"
        
    class Meta:
        ordering = ['-created_at']


class Invitation(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('ACCEPTED', 'Accepted'),
        ('DECLINED', 'Declined'),
        ('EXPIRED', 'Expired'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='invitations')
    client = models.ForeignKey(ClientProfile, on_delete=models.CASCADE, related_name='sent_invitations')
    freelancer = models.ForeignKey(FreelancerProfile, on_delete=models.CASCADE, related_name='received_invitations')
    token = models.CharField(max_length=100, unique=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    message = models.TextField(blank=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Invitation for {self.freelancer.user.username} to {self.project.title}"
    
    def is_expired(self):
        return timezone.now() > self.expires_at
    
    def save(self, *args, **kwargs):
        # Set expiration time if not already set
        if not self.expires_at:
            self.expires_at = timezone.now() + timezone.timedelta(hours=72)
        super().save(*args, **kwargs)
    
    class Meta:
        ordering = ['-created_at']


class FreelancerRequest(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('EXPIRED', 'Expired'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='requests')
    freelancer = models.ForeignKey(FreelancerProfile, on_delete=models.CASCADE, related_name='sent_requests')
    message = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Request from {self.freelancer.user.username} for {self.project.title}"
    
    def is_expired(self):
        return timezone.now() > self.expires_at
    
    def save(self, *args, **kwargs):
        # Set expiration time if not already set
        if not self.expires_at:
            self.expires_at = timezone.now() + timezone.timedelta(hours=72)
        super().save(*args, **kwargs)
    
    class Meta:
        ordering = ['-created_at']
        unique_together = ['project', 'freelancer']


class Role(models.Model):
    PREDEFINED_ROLES = [
        ('DEVELOPER', 'Developer'),
        ('DESIGNER', 'Designer'),
        ('TESTER', 'Tester'),
        ('PROJECT_MANAGER', 'Project Manager'),
        ('CONTENT_WRITER', 'Content Writer'),
        ('CUSTOM', 'Custom'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='roles')
    freelancer = models.ForeignKey(FreelancerProfile, on_delete=models.CASCADE, related_name='project_roles')
    name = models.CharField(max_length=50, choices=PREDEFINED_ROLES, default='DEVELOPER')
    custom_name = models.CharField(max_length=50, blank=True, null=True)
    assigned_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        if self.name == 'CUSTOM' and self.custom_name:
            return f"{self.custom_name} - {self.freelancer.user.username} in {self.project.title}"
        return f"{self.get_name_display()} - {self.freelancer.user.username} in {self.project.title}"
    
    class Meta:
        unique_together = ['project', 'freelancer', 'name']


class Milestone(models.Model):
    STATUS_CHOICES = [
        ('NOT_STARTED', 'Not Started'),
        ('IN_PROGRESS', 'In Progress'),
        ('COMPLETED', 'Completed'),
        ('OVERDUE', 'Overdue'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='milestones')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    due_date = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='NOT_STARTED')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.title} - {self.project.title}"
    
    def is_overdue(self):
        return self.due_date < timezone.now() and self.status != 'COMPLETED'
    
    def save(self, *args, **kwargs):
        # Update status to OVERDUE if past due date and not completed
        if self.is_overdue() and self.status != 'OVERDUE':
            self.status = 'OVERDUE'
        super().save(*args, **kwargs)
    
    class Meta:
        ordering = ['due_date']


class Activity(models.Model):
    ACTION_TYPES = [
        ('INVITATION_SENT', 'Invitation Sent'),
        ('INVITATION_ACCEPTED', 'Invitation Accepted'),
        ('INVITATION_DECLINED', 'Invitation Declined'),
        ('REQUEST_SENT', 'Request Sent'),
        ('REQUEST_APPROVED', 'Request Approved'),
        ('REQUEST_REJECTED', 'Request Rejected'),
        ('ROLE_ASSIGNED', 'Role Assigned'),
        ('ROLE_UPDATED', 'Role Updated'),
        ('ROLE_REMOVED', 'Role Removed'),
        ('MILESTONE_CREATED', 'Milestone Created'),
        ('MILESTONE_UPDATED', 'Milestone Updated'),
        ('MILESTONE_COMPLETED', 'Milestone Completed'),
        ('PROJECT_CREATED', 'Project Created'),
        ('PROJECT_UPDATED', 'Project Updated'),
        ('PROJECT_STATUS_CHANGED', 'Project Status Changed'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='activities')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='activities')
    action_type = models.CharField(max_length=30, choices=ACTION_TYPES)
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.get_action_type_display()} by {self.actor.username} on {self.project.title}"
    
    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'Activities'