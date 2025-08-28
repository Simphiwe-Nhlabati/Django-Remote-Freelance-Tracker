from functools import wraps
from django_ratelimit.decorators import ratelimit as django_ratelimit
from django.http import JsonResponse
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


def rate_limit(group=None, key='ip', rate=None, method=['POST'], block=True):
    """
    A decorator to apply rate limiting to views.
    
    Args:
        group (str, optional): Group name for rate limiting. Defaults to None.
        key (str, optional): The key to use for rate limiting. Can be 'ip', 'user', or 'post:field_name'.
        rate (str, optional): Rate limit string (e.g., '100/m' for 100 requests per minute).
        method (list, optional): List of HTTP methods to apply rate limiting to.
        block (bool, optional): Whether to block the request if rate limit is exceeded.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            # If no rate is provided, use default rates from settings
            if rate is None:
                if request.user.is_authenticated:
                    rate_str = settings.RATE_LIMITS.get('user', '1000/m')
                else:
                    rate_str = settings.RATE_LIMITS.get('anon', '100/m')
            else:
                rate_str = rate
            
            # Apply the rate limit
            ratelimited = django_ratelimit(
                key=key,
                rate=rate_str,
                method=method,
                block=block
            )(view_func)
            
            # Call the rate-limited view
            return ratelimited(request, *args, **kwargs)
        
        return _wrapped_view
    return decorator


def sensitive_endpoint(rate=None):
    """
    A decorator for sensitive endpoints that should have stricter rate limits.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            # Use the provided rate or fall back to the sensitive rate from settings
            rate_str = rate or settings.RATE_LIMITS.get('sensitive', '10/m')
            
            # Apply rate limiting
            ratelimited = django_ratelimit(
                key='user' if request.user.is_authenticated else 'ip',
                rate=rate_str,
                method=['POST', 'PUT', 'DELETE'],
                block=True
            )(view_func)
            
            return ratelimited(request, *args, **kwargs)
        
        return _wrapped_view
    return decorator

def rate_limited_response(exception):
    """
    Custom response when rate limit is exceeded.
    """
    logger.warning(f"Rate limit exceeded: {exception}")
    return JsonResponse(
        {
            'status': 'error',
            'message': 'Request was throttled. Please try again later.',
            'code': 'rate_limit_exceeded',
            'detail': str(exception)
        },
        status=429
    )
