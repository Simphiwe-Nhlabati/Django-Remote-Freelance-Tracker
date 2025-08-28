from rest_framework.permissions import BasePermission


class HasRole(BasePermission):
    """
    Permission class to check if the user has a specific role.
    """
    required_role = None  # set on view or per-class

    def has_permission(self, request, view):
        role = getattr(view, "required_role", self.required_role)
        if not role:
            return True
        user = request.user
        return user.is_authenticated and user.groups.filter(name=role).exists()