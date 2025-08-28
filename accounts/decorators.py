from functools import wraps
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.conf import settings


def role_required(*allowed_roles, login_url=None, raise_exception=True):
    """
    Decorator that checks if the user has one of the allowed roles.
    - Supports multiple roles (e.g., @roles_required('freelancer', 'client'))
    - Redirects to login if unauthenticated
    - Can raise PermissionDenied for unauthorized roles

    Args:
        allowed_roles: one or more role strings (e.g. 'freelancer', 'client')
        login_url: Optional custom login URL
        raise_exception: If True, raises PermissionDenied instead of redirecting
    """

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect(login_url or settings.LOGIN_URL)

            # If allowed_roles is empty, it means no restriction
            if allowed_roles and request.user.role not in allowed_roles:
                if raise_exception:
                    raise PermissionDenied("You don't have permission to access this page.")
                return redirect(login_url or settings.LOGIN_URL)

            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator


# Optional shorthand for single-role checks
def freelancer_required(view_func=None, **kwargs):
    return role_required('freelancer', **kwargs)(view_func)


def client_required(view_func=None, **kwargs):
    return role_required('client', **kwargs)(view_func)