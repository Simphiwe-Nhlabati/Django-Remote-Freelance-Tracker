"""
URL configuration for time_tracking API endpoints.

This module defines the URL routing for the time tracking application,
including API versioning, authentication, and documentation endpoints.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)

from .views import (
    ClientViewSet, ProjectViewSet, MilestoneViewSet, UserProfileViewSet,
    TimeEntryViewSet, InvoiceViewSet, InvoiceLineViewSet, ScreenshotViewSet, 
    ReportViewSet
)

# App namespace for URL reversing
app_name = 'time_tracking_api'

# API versioning - increment this for breaking changes
API_VERSION = 'v1'
API_BASE_PATH = f'api/{API_VERSION}/'

# Schema view for API documentation
schema_view = get_schema_view(
    openapi.Info(
        title="Time Tracking API",
        default_version=API_VERSION,
        description="""
        REST API for Time Tracking Application.
        
        This API provides endpoints for managing clients, projects, time entries,
        invoices, and more. All endpoints require JWT authentication.
        """,
        terms_of_service="https://www.example.com/terms/",
        contact=openapi.Contact(email="support@example.com"),
        license=openapi.License(name="Proprietary"),
    ),
    public=True,
    permission_classes=[permissions.IsAuthenticated],
    urlconf='time_tracking.urls',
)

def create_router():
    """Create and configure the default router with all ViewSets."""
    router = DefaultRouter(trailing_slash=False)
    
    # Core resources
    router.register(r'clients', ClientViewSet, basename='client')
    router.register(r'projects', ProjectViewSet, basename='project')
    router.register(r'milestones', MilestoneViewSet, basename='milestone')
    
    # Time tracking
    router.register(r'time-entries', TimeEntryViewSet, basename='timeentry')
    
    # Billing
    router.register(r'invoices', InvoiceViewSet, basename='invoice')
    router.register(r'invoice-lines', InvoiceLineViewSet, basename='invoiceline')
    
    # User management
    router.register(r'users', UserProfileViewSet, basename='user')
    
    # Media
    router.register(r'screenshots', ScreenshotViewSet, basename='screenshot')
    
    return router

def get_custom_urls():
    """Define custom URL patterns that don't fit the ViewSet pattern."""
    return [
        # Time Entry actions
        path(
            'time-entries/<int:pk>/submit/',
            TimeEntryViewSet.as_view({'post': 'submit'}),
            name='timeentry-submit'
        ),
        path(
            'time-entries/<int:pk>/approve/',
            TimeEntryViewSet.as_view({'post': 'approve'}),
            name='timeentry-approve'
        ),
        path(
            'time-entries/summary/<str:period>/',
            TimeEntryViewSet.as_view({'get': 'time_summary'}),
            name='timeentry-summary'
        ),
        
        # Invoice actions
        path(
            'invoices/generate-from-entries/',
            InvoiceViewSet.as_view({'post': 'create_from_time_entries'}),
            name='invoice-generate'
        ),
        
        # Reports
        path('reports/time/', ReportViewSet.as_view({'get': 'list'}), name='report-list'),
        
        # Authentication
        path('auth/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
        path('auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
        path('auth/token/verify/', TokenVerifyView.as_view(), name='token_verify'),
    ]


def get_documentation_urls():
    """Return URL patterns for API documentation."""
    return [
        # Swagger UI
        path(
            'docs/swagger/',
            schema_view.with_ui('swagger', cache_timeout=0),
            name='schema-swagger-ui'
        ),
        # ReDoc
        path(
            'docs/redoc/',
            schema_view.with_ui('redoc', cache_timeout=0),
            name='schema-redoc'
        ),
        # JSON schema
        path(
            'docs/schema/',
            schema_view.without_ui(cache_timeout=0),
            name='schema-json'
        ),
    ]

def get_legacy_urls():
    """Return legacy URL patterns for backward compatibility."""
    return [
        # Legacy auth endpoints (deprecated)
        path('token/', TokenObtainPairView.as_view(), name='token_obtain_pair_legacy'),
        path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh_legacy'),
    ]


# Initialize router and URL patterns
router = create_router()

# Main URL patterns
urlpatterns = [
    # API v1 endpoints
    path(API_BASE_PATH, include([
        # Include all router URLs
        path('', include(router.urls)),
        # Include custom endpoints
        *get_custom_urls(),
    ])),
    
    # Documentation
    path('api/docs/', include(get_documentation_urls())),
    
    # Legacy endpoints (deprecated)
    *get_legacy_urls(),
]