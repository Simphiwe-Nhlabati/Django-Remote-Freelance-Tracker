"""
Common view mixins for the time tracking application.
"""
from functools import wraps
from typing import Callable, Type, TypeVar, Any, Optional

from django.core.cache import cache
from django.views.decorators.cache import cache_page
from django.views.decorators.vary import vary_on_cookie
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import UserRateThrottle

# Type variable for generic type hints
T = TypeVar('T', bound=APIView)


class RateLimitedMixin:
    """Mixin to apply rate limiting to views."""
    # Default rate limits (can be overridden in subclasses)
    throttle_scope = 'default'
    throttle_classes = [UserRateThrottle]


class CachedAPIViewMixin:
    """
    Mixin to add caching to API views.
    
    Usage:
        class MyView(CachedAPIViewMixin, APIView):
            cache_timeout = 60 * 5  # 5 minutes
            cache_key_prefix = 'my_view_'
            
            def get_cache_key(self, *args, **kwargs):
                # Customize cache key based on request
                return f"{self.cache_key_prefix}{self.request.user.id}"
    """
    cache_timeout = 60 * 5  # Default: 5 minutes
    cache_key_prefix = 'cached_api_'
    use_cache = True
    
    def get_cache_key(self, *args, **kwargs) -> str:
        """Generate a cache key for the current request."""
        return f"{self.cache_key_prefix}{self.request.path}"
    
    def get_cache_timeout(self) -> int:
        """Get the cache timeout in seconds."""
        return self.cache_timeout
    
    def get_cached_response(self, *args, **kwargs) -> Optional[Response]:
        """Get response from cache if available."""
        if not self.use_cache:
            return None
            
        cache_key = self.get_cache_key(*args, **kwargs)
        return cache.get(cache_key)
    
    def cache_response(self, response: Response, *args, **kwargs) -> None:
        """Cache the response if needed."""
        if not self.use_cache or not response or response.status_code != status.HTTP_200_OK:
            return
            
        cache_key = self.get_cache_key(*args, **kwargs)
        timeout = self.get_cache_timeout()
        cache.set(cache_key, response, timeout)
    
    def invalidate_cache(self, *args, **kwargs) -> None:
        """Invalidate the cache for this view."""
        cache_key = self.get_cache_key(*args, **kwargs)
        cache.delete(cache_key)


def cache_view(timeout: int = 300, key_prefix: Optional[str] = None):
    """
    Decorator to cache a view's response.
    
    Args:
        timeout: Cache timeout in seconds (default: 5 minutes)
        key_prefix: Optional prefix for the cache key
    """
    def decorator(view_func: Callable) -> Callable:
        @wraps(view_func)
        def _wrapped_view(self, request, *args, **kwargs):
            # Generate cache key
            prefix = key_prefix or f"view_cache_{view_func.__name__}_"
            cache_key = f"{prefix}{request.path}"
            
            # Check cache for GET requests
            if request.method == 'GET':
                cached_response = cache.get(cache_key)
                if cached_response:
                    return cached_response
            
            # Call the view function
            response = view_func(self, request, *args, **kwargs)
            
            # Cache successful GET responses
            if request.method == 'GET' and response.status_code == status.HTTP_200_OK:
                cache.set(cache_key, response, timeout)
            
            return response
        return _wrapped_view
    return decorator
