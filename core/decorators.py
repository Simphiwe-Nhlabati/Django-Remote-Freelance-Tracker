"""Common decorators for authentication, caching, and rate limiting."""
import logging
from functools import wraps

from django.core.cache import caches
from django.utils.decorators import method_decorator
from django_ratelimit.decorators import ratelimit  # noqa: E501,I001

from rest_framework import status
from rest_framework.decorators import (
    authentication_classes,
    permission_classes,
)  # noqa: E501
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.authentication import JWTAuthentication

logger = logging.getLogger(__name__)


def jwt_required(view_func):
    """Decorator to enforce JWT authentication."""
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        return authentication_classes([JWTAuthentication])(
            permission_classes([IsAuthenticated])(view_func)
        )(request, *args, **kwargs)
    return _wrapped_view



def cached_view(timeout=60 * 15, key_prefix='view', cache_alias='default'):
    """Cache the view response.

    Args:
        timeout: Cache timeout in seconds
        key_prefix: Prefix for cache key
        cache_alias: Cache alias to use
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            cache = caches[cache_alias]
            path = request.get_full_path()
            cache_key = f'{key_prefix}:{path}'

            # Try to get from cache
            response = cache.get(cache_key)
            if response is not None:
                return response

            # Call the view if not in cache
            response = view_func(request, *args, **kwargs)

            # Cache the response if it's a successful response
            if response.status_code == status.HTTP_200_OK:
                cache.set(cache_key, response, timeout)

            return response
        return _wrapped_view
    return decorator

def rate_limited(rate='100/h', key='ip', method=None):
    """Apply rate limiting to a view.

    Args:
        rate: Rate limit string
        key: What to rate limit on
        method: HTTP methods to apply rate limiting to
    """  # noqa: E501,I001
    if method is None:
        method = ['POST', 'PUT', 'DELETE']

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if request.method in method:
                return ratelimit(
                    key=key,
                    rate=rate,
                    method=method
                )(view_func)(request, *args, **kwargs)
            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator

def class_view_decorator(function_decorator):
    """Convert a function based decorator into a class based decorator."""

    def simple_decorator(View):
        View.dispatch = method_decorator(function_decorator)(View.dispatch)
        return View

    return simple_decorator

def cache_response(timeout=60 * 15, key_func=None, cache_alias='default'):
    """Cache the response of a view.

    Args:
        timeout: Cache timeout in seconds. Defaults to 15 minutes.
        key_func: Function to generate cache key. If None, uses
            request.get_full_path().
        cache_alias: Cache alias to use from settings.CACHES.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            cache = caches[cache_alias]
            path = request.get_full_path()
            key = key_func(request) if key_func else f'view_cache_{path}'

            # Try to get from cache
            response = cache.get(key)
            if response is not None:
                return response

            # Call the view if not in cache
            response = view_func(request, *args, **kwargs)

            # Only cache successful responses
            if response.status_code == status.HTTP_200_OK:
                cache.set(key, response, timeout)

            return response

        return _wrapped_view

    return decorator
