from rest_framework import permissions
from projects.models import Project, Role, Invitation, FreelancerRequest
from accounts.models import FreelancerProfile, ClientProfile


class IsClientOwner(permissions.BasePermission):
    """Permission to check if the user is the client owner of the project."""
    
    def has_permission(self, request, view):
        # Allow all authenticated users to list projects
        return request.user and request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        # Check if the user is the client owner of the project
        if hasattr(obj, 'client'):
            # For Project objects
            return obj.client.user == request.user
        elif hasattr(obj, 'project'):
            # For objects related to a project (Invitation, Milestone, etc.)
            return obj.project.client.user == request.user
        return False


class IsFreelancerInProject(permissions.BasePermission):
    """Permission to check if the user is a freelancer in the project."""
    
    def has_permission(self, request, view):
        # Allow all authenticated users to list projects
        return request.user and request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        # Check if the user is a freelancer in the project
        try:
            freelancer = FreelancerProfile.objects.get(user=request.user)
            
            if hasattr(obj, 'roles'):
                # For Project objects
                return obj.roles.filter(freelancer=freelancer).exists()
            elif hasattr(obj, 'project') and hasattr(obj.project, 'roles'):
                # For objects related to a project (Milestone, etc.)
                return obj.project.roles.filter(freelancer=freelancer).exists()
            
            return False
        except FreelancerProfile.DoesNotExist:
            return False


class IsProjectParticipant(permissions.BasePermission):
    """Permission to check if the user is either the client owner or a freelancer in the project."""
    
    def has_permission(self, request, view):
        # Allow all authenticated users to list projects
        return request.user and request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        # Check if the user is the client owner
        client_owner = IsClientOwner()
        if client_owner.has_object_permission(request, view, obj):
            return True
        
        # Check if the user is a freelancer in the project
        freelancer_in_project = IsFreelancerInProject()
        return freelancer_in_project.has_object_permission(request, view, obj)


class IsInvitationRecipient(permissions.BasePermission):
    """Permission to check if the user is the recipient of the invitation."""
    
    def has_permission(self, request, view):
        # Allow all authenticated users
        return request.user and request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        # Check if the user is the recipient of the invitation
        if isinstance(obj, Invitation):
            return obj.freelancer.user == request.user
        return False


class IsRequestSender(permissions.BasePermission):
    """Permission to check if the user is the sender of the freelancer request."""
    
    def has_permission(self, request, view):
        # Allow all authenticated users
        return request.user and request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        # Check if the user is the sender of the request
        if isinstance(obj, FreelancerRequest):
            return obj.freelancer.user == request.user
        return False


class IsClientUser(permissions.BasePermission):
    """Permission to check if the user has a client profile."""
    
    def has_permission(self, request, view):
        # Check if the user is authenticated and has a client profile
        return request.user and request.user.is_authenticated and \
               hasattr(request.user, 'role') and request.user.role == 'client'


class IsFreelancerUser(permissions.BasePermission):
    """Permission to check if the user has a freelancer profile."""
    
    def has_permission(self, request, view):
        # Check if the user is authenticated and has a freelancer profile
        return request.user and request.user.is_authenticated and \
               hasattr(request.user, 'role') and request.user.role == 'freelancer'


class ReadOnly(permissions.BasePermission):
    """Permission to allow read-only access."""
    
    def has_permission(self, request, view):
        # Allow GET, HEAD, OPTIONS requests
        return request.method in permissions.SAFE_METHODS