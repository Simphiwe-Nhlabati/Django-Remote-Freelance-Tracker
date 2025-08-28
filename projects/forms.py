from django import forms
from django.utils import timezone
import uuid
from .models import Project, Milestone, Role, Invitation, FreelancerRequest
from accounts.models import FreelancerProfile


class ProjectForm(forms.ModelForm):
    """Form for creating and updating projects."""
    class Meta:
        model = Project
        fields = ['title', 'description', 'status']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
        }


class MilestoneForm(forms.ModelForm):
    """Form for creating and updating milestones."""
    class Meta:
        model = Milestone
        fields = ['title', 'description', 'due_date', 'status']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'due_date': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        }


class RoleForm(forms.ModelForm):
    """Form for creating and updating roles."""
    class Meta:
        model = Role
        fields = ['freelancer', 'name', 'custom_name']
        widgets = {
            'custom_name': forms.TextInput(attrs={'placeholder': 'Custom role name (if selected Custom)'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['custom_name'].required = False


class InvitationForm(forms.ModelForm):
    """Form for creating project invitations."""
    class Meta:
        model = Invitation
        fields = ['freelancer', 'message']
        widgets = {
            'message': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Enter a message to the freelancer'}),
        }
    
    def __init__(self, *args, **kwargs):
        self.project = kwargs.pop('project', None)
        self.client = kwargs.pop('client', None)
        super().__init__(*args, **kwargs)
        
        # Filter freelancers who are not already part of the project
        if self.project:
            existing_freelancers = Role.objects.filter(project=self.project).values_list('freelancer', flat=True)
            self.fields['freelancer'].queryset = FreelancerProfile.objects.exclude(id__in=existing_freelancers)
    
    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.project = self.project
        instance.client = self.client
        instance.token = uuid.uuid4().hex
        instance.expires_at = timezone.now() + timezone.timedelta(days=7)
        
        if commit:
            instance.save()
        return instance


class FreelancerRequestForm(forms.ModelForm):
    """Form for freelancers to request to join a project."""
    class Meta:
        model = FreelancerRequest
        fields = ['message']
        widgets = {
            'message': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Explain why you want to join this project'}),
        }
    
    def __init__(self, *args, **kwargs):
        self.project = kwargs.pop('project', None)
        self.freelancer = kwargs.pop('freelancer', None)
        super().__init__(*args, **kwargs)
    
    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.project = self.project
        instance.freelancer = self.freelancer
        instance.expires_at = timezone.now() + timezone.timedelta(days=7)
        
        if commit:
            instance.save()
        return instance