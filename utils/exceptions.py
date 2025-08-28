"""
Custom exception handlers for the API.
"""
from rest_framework.views import exception_handler
from rest_framework import status
from rest_framework.response import Response
import logging

logger = logging.getLogger(__name__)

def custom_exception_handler(exc, context):
    """
    Custom exception handler that standardizes error responses.
    """
    # Call REST framework's default exception handler first
    response = exception_handler(exc, context)
    
    if response is not None:
        # Add error code to the response
        error_code = getattr(exc, 'code', 'error')
        error_data = {
            'status_code': response.status_code,
            'error_code': error_code,
            'message': str(exc.detail) if hasattr(exc, 'detail') else str(exc),
        }
        
        # Log the error
        logger.error(
            f"API Error: {error_data}",
            exc_info=True,
            extra={
                'status_code': response.status_code,
                'error_code': error_code,
                'request': context['request'].__dict__,
            }
        )
        
        response.data = error_data
    else:
        # For unhandled exceptions
        error_data = {
            'status_code': status.HTTP_500_INTERNAL_SERVER_ERROR,
            'error_code': 'server_error',
            'message': 'An unexpected error occurred.',
        }
        
        # Log the error
        logger.critical(
            "Unhandled exception",
            exc_info=True,
            extra={
                'request': context['request'].__dict__,
            }
        )
        
        response = Response(error_data, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    return response
