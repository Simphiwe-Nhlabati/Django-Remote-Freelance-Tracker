from rest_framework import permissions
from accounts.models import CustomUser, ClientProfile # New import


class IsProjectClient(permissions.BasePermission):
    """
    Custom permission to only allow project clients to approve time entries.
    """
    def has_object_permission(self, request, view, obj):
        # Read permissions are allowed to any authenticated request,
        # so we'll always allow GET, HEAD or OPTIONS requests.
        if request.method in permissions.SAFE_METHODS:
            return True

        # Check if the request.user is a client user
        if hasattr(request.user, 'role') and request.user.role == 'client':
            try:
                # Get the ClientProfile associated with the request.user
                client_profile = ClientProfile.objects.get(user=request.user)
                # Check if the company_name in ClientProfile matches the name of the project's client
                if client_profile.company_name == obj.project.client.name:
                    return True
            except ClientProfile.DoesNotExist:
                pass # User is a client but has no ClientProfile, or ClientProfile doesn't match

        return False # Default to false if not a client or no match


class IsTimeEntryOwner(permissions.BasePermission):
    """
    Custom permission to only allow owners of a time entry to submit it.
    """
    def has_object_permission(self, request, view, obj):
        # Read permissions are allowed to any authenticated request.
        if request.method in permissions.SAFE_METHODS:
            return True

        # Write permissions are only allowed to the owner of the time entry.
        return obj.user == request.user
