import logging
import csv
from typing import List, Dict, Any, Optional

from django.db import transaction
from django.db.models import Sum, F, Q, Prefetch
from django.http import HttpResponse, HttpRequest
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated, IsAdminUser, SAFE_METHODS
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle, AnonRateThrottle

from .models import (
    Client, Project, Milestone, UserProfile, TimeEntry, 
    Invoice, InvoiceLine, Screenshot
)
from .serializers import (
    ClientSerializer, ProjectSerializer, MilestoneSerializer, 
    UserProfileSerializer, TimeEntrySerializer, InvoiceSerializer, 
    InvoiceLineSerializer, ScreenshotSerializer
)
from .services.invoicing import create_invoice_from_time_entries
from .mixins import RateLimitedMixin, CachedAPIViewMixin, cache_view
from .permissions import (
    IsProjectClient, IsTimeEntryOwner
)

# Configure logging
logger = logging.getLogger(__name__)

# Rate limiting configuration
class BurstRateThrottle(UserRateThrottle):
    scope = 'burst'

class SustainedRateThrottle(UserRateThrottle):
    scope = 'sustained'


class ClientViewSet(RateLimitedMixin, CachedAPIViewMixin, viewsets.ModelViewSet):
    """
    API endpoint for managing clients.
    
    This viewset provides CRUD operations for clients with JWT authentication,
    rate limiting, and response caching.
    """
    queryset = Client.objects.all()
    serializer_class = ClientSerializer
    permission_classes = [IsAuthenticated]
    throttle_classes = [SustainedRateThrottle, BurstRateThrottle]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['name', 'email', 'phone', 'is_active']
    search_fields = ['name', 'email', 'phone']
    ordering_fields = ['name', 'created_at', 'updated_at']
    ordering = ['name']
    cache_timeout = 60 * 5  # 5 minutes
    cache_key_prefix = 'clients_'
    
    def get_queryset(self):
        """
        Optionally filter clients by the current user's permissions.
        Non-admin users can only see active clients.
        """
        queryset = super().get_queryset()
        if not self.request.user.is_staff:
            queryset = queryset.filter(is_active=True)
        return queryset
    
    def get_cache_key(self, *args, **kwargs) -> str:
        """Generate a cache key that includes query parameters."""
        query_params = '&'.join([f"{k}={v}" for k, v in self.request.query_params.items()])
        return f"{self.cache_key_prefix}{self.request.path}?{query_params}"
    
    @cache_view(timeout=300, key_prefix='clients_list_')
    def list(self, request, *args, **kwargs):
        """List all clients with caching."""
        return super().list(request, *args, **kwargs)
    
    @cache_view(timeout=3600, key_prefix='client_retrieve_')
    def retrieve(self, request, *args, **kwargs):
        """Retrieve a client with caching."""
        return super().retrieve(request, *args, **kwargs)
    
    def create(self, request, *args, **kwargs):
        """Create a new client and invalidate the cache."""
        response = super().create(request, *args, **kwargs)
        if response.status_code == status.HTTP_201_CREATED:
            self.invalidate_cache()
        return response
    
    def update(self, request, *args, **kwargs):
        """Update a client and invalidate the cache."""
        response = super().update(request, *args, **kwargs)
        if response.status_code == status.HTTP_200_OK:
            self.invalidate_cache()
        return response
    
    def destroy(self, request, *args, **kwargs):
        """Delete a client and invalidate the cache."""
        response = super().destroy(request, *args, **kwargs)
        if response.status_code == status.HTTP_204_NO_CONTENT:
            self.invalidate_cache()
        return response


class ProjectViewSet(RateLimitedMixin, CachedAPIViewMixin, viewsets.ModelViewSet):
    """
    API endpoint for managing projects.
    
    This viewset provides CRUD operations for projects with JWT authentication,
    rate limiting, and response caching.
    """
    queryset = Project.objects.select_related('client').all()
    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated, IsProjectClient | IsAdminUser]
    throttle_classes = [SustainedRateThrottle, BurstRateThrottle]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'client__name', 'description']
    filterset_fields = ['client', 'status', 'is_active', 'start_date', 'end_date']
    ordering_fields = ['name', 'start_date', 'end_date', 'created_at', 'updated_at']
    ordering = ['-start_date', 'name']
    cache_timeout = 60 * 5  # 5 minutes
    cache_key_prefix = 'projects_'
    
    def get_queryset(self):
        """
        Filter projects based on user permissions.
        - Admins can see all projects
        - Regular users can only see their assigned projects or public projects
        """
        queryset = super().get_queryset()
        user = self.request.user
        
        if not user.is_staff:
            queryset = queryset.filter(
                Q(is_public=True) | 
                Q(team_members=user) |
                Q(client__owner=user)
            ).distinct()
            
        return queryset
    
    def get_cache_key(self, *args, **kwargs) -> str:
        """Generate a cache key that includes query parameters and user context."""
        user_id = self.request.user.id
        query_params = '&'.join(
            f"{k}={v}" 
            for k, v in sorted(self.request.query_params.items())
        )
        return f"{self.cache_key_prefix}user_{user_id}_{self.request.path}?{query_params}"
    
    @cache_view(timeout=300, key_prefix='projects_list_')
    def list(self, request, *args, **kwargs):
        """List all projects with caching."""
        return super().list(request, *args, **kwargs)
    
    @cache_view(timeout=3600, key_prefix='project_retrieve_')
    def retrieve(self, request, *args, **kwargs):
        """Retrieve a project with caching."""
        return super().retrieve(request, *args, **kwargs)
    
    def create(self, request, *args, **kwargs):
        """Create a new project and invalidate the cache."""
        response = super().create(request, *args, **kwargs)
        if response.status_code == status.HTTP_201_CREATED:
            self.invalidate_cache()
        return response
    
    def update(self, request, *args, **kwargs):
        """Update a project and invalidate the cache."""
        response = super().update(request, *args, **kwargs)
        if response.status_code == status.HTTP_200_OK:
            self.invalidate_cache()
        return response
    
    def destroy(self, request, *args, **kwargs):
        """Delete a project and invalidate the cache."""
        response = super().destroy(request, *args, **kwargs)
        if response.status_code == status.HTTP_204_NO_CONTENT:
            self.invalidate_cache()
        return response
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def add_team_member(self, request, pk=None):
        """Add a team member to the project."""
        project = self.get_object()
        user_id = request.data.get('user_id')
        
        if not user_id:
            return Response(
                {'error': 'user_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
            
        try:
            user = UserProfile.objects.get(id=user_id)
            project.team_members.add(user)
            project.save()
            self.invalidate_cache()
            return Response(
                {'status': 'team member added'},
                status=status.HTTP_200_OK
            )
        except UserProfile.DoesNotExist:
            return Response(
                {'error': 'User not found'},
                status=status.HTTP_404_NOT_FOUND
            )


class MilestoneViewSet(viewsets.ModelViewSet):
    queryset = Milestone.objects.select_related('project').all()
    serializer_class = MilestoneSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['project']


class UserProfileViewSet(viewsets.ModelViewSet):
    queryset = UserProfile.objects.select_related('user').all()
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]


class TimeEntryViewSet(RateLimitedMixin, CachedAPIViewMixin, viewsets.ModelViewSet):
    """
    API endpoint for managing time entries.
    
    This viewset provides CRUD operations for time entries with JWT authentication,
    rate limiting, and response caching. It enforces time entry ownership and provides
    additional actions for time tracking workflows.
    """
    queryset = TimeEntry.objects.select_related('project', 'user', 'project__client').all()
    serializer_class = TimeEntrySerializer
    permission_classes = [IsAuthenticated, IsTimeEntryOwner | IsAdminUser]
    throttle_classes = [SustainedRateThrottle, BurstRateThrottle]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['project__name', 'notes', 'project__client__name']
    filterset_fields = {
        'project': ['exact', 'in'],
        'user': ['exact'],
        'date': ['exact', 'gte', 'lte', 'range'],
        'is_billable': ['exact'],
        'status': ['exact', 'in'],
        'project__client': ['exact']
    }
    ordering_fields = [
        'date', 'start_time', 'end_time', 'duration', 
        'project__name', 'project__client__name'
    ]
    ordering = ['-date', '-start_time']
    cache_timeout = 60 * 2  # 2 minutes - shorter cache for frequently updated data
    cache_key_prefix = 'time_entries_'
    
    def get_queryset(self):
        """
        Filter time entries based on user permissions:
        - Admins can see all time entries
        - Regular users can only see their own time entries
        - Project managers can see time entries for their projects
        """
        queryset = super().get_queryset()
        user = self.request.user
        
        if not user.is_staff:
            # Regular users can only see their own time entries
            queryset = queryset.filter(user=user)
            
            # Project managers can see time entries for their projects
            managed_projects = Project.objects.filter(
                Q(manager=user) | Q(team_members=user)
            ).distinct()
            
            queryset = queryset.filter(
                Q(user=user) | 
                Q(project__in=managed_projects)
            ).distinct()
            
        return queryset
    
    def get_cache_key(self, *args, **kwargs) -> str:
        """Generate a cache key that includes user context and query parameters."""
        user_id = self.request.user.id
        query_params = '&'.join(
            f"{k}={v}" 
            for k, v in sorted(self.request.query_params.items())
        )
        return f"{self.cache_key_prefix}user_{user_id}_{self.request.path}?{query_params}"
    
    @cache_view(timeout=120, key_prefix='time_entries_list_')
    def list(self, request, *args, **kwargs):
        """List time entries with caching."""
        return super().list(request, *args, **kwargs)
    
    @cache_view(timeout=300, key_prefix='time_entry_retrieve_')
    def retrieve(self, request, *args, **kwargs):
        """Retrieve a time entry with caching."""
        return super().retrieve(request, *args, **kwargs)
    
    def create(self, request, *args, **kwargs):
        """Create a new time entry and invalidate the cache."""
        # Set the current user as the owner if not specified
        if not request.data.get('user'):
            request.data['user'] = request.user.id
            
        response = super().create(request, *args, **kwargs)
        if response.status_code == status.HTTP_201_CREATED:
            self.invalidate_cache()
        return response
    
    def update(self, request, *args, **kwargs):
        """Update a time entry and invalidate the cache."""
        response = super().update(request, *args, **kwargs)
        if response.status_code == status.HTTP_200_OK:
            self.invalidate_cache()
        return response
    
    def destroy(self, request, *args, **kwargs):
        """Delete a time entry and invalidate the cache."""
        response = super().destroy(request, *args, **kwargs)
        if response.status_code == status.HTTP_204_NO_CONTENT:
            self.invalidate_cache()
        return response
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def submit(self, request, pk=None):
        """Submit a time entry for approval."""
        time_entry = self.get_object()
        
        # Check if the user has permission to submit this time entry
        if not (request.user == time_entry.user or request.user.is_staff):
            return Response(
                {'error': 'You do not have permission to submit this time entry'},
                status=status.HTTP_403_FORBIDDEN
            )
            
        if time_entry.status != 'draft':
            return Response(
                {'error': 'Only draft time entries can be submitted'},
                status=status.HTTP_400_BAD_REQUEST
            )
            
        time_entry.status = 'submitted'
        time_entry.save()
        self.invalidate_cache()
        
        # TODO: Send notification to approver
        
        return Response(
            {'status': 'time entry submitted for approval'},
            status=status.HTTP_200_OK
        )
    
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def approve(self, request, pk=None):
        """Approve a submitted time entry."""
        time_entry = self.get_object()
        
        # Check if the user has permission to approve this time entry
        is_project_manager = (
            time_entry.project.manager == request.user or 
            request.user.is_staff
        )
        
        if not is_project_manager:
            return Response(
                {'error': 'You do not have permission to approve this time entry'},
                status=status.HTTP_403_FORBIDDEN
            )
            
        if time_entry.status != 'submitted':
            return Response(
                {'error': 'Only submitted time entries can be approved'},
                status=status.HTTP_400_BAD_REQUEST
            )
            
        time_entry.status = 'approved'
        time_entry.approved_by = request.user
        time_entry.approved_at = timezone.now()
        time_entry.save()
        self.invalidate_cache()
        
        # TODO: Send notification to user
        
        return Response(
            {'status': 'time entry approved'},
            status=status.HTTP_200_OK
        )
    
    @action(detail=False, methods=['get'], 
             url_path='summary/(?P<period>\w+)')
    def time_summary(self, request, period: str = None) -> Response:
        """Get a summary of time entries for the current user.
        
        Args:
            period: Time period for the summary. 
                   One of: 'day', 'week', 'month', 'year'
            
        Returns:
            Response: JSON response containing the time summary
            
        Example response:
            {
                'period': 'week',
                'total_hours': 40.5,
                'summary': [
                    {
                        'date': '2023-01-01',
                        'total_hours': 8.0,
                        'billable_hours': 6.0,
                        'non_billable_hours': 2.0
                    }
                ]
            }
        """
        # Input validation
        valid_periods = ['day', 'week', 'month', 'year']
        if not period or period not in valid_periods:
            return Response(
                {
                    'error': (
                        'Invalid period. Must be one of: '
                        f"{', '.join(valid_periods)}"
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )
            
        try:
            # Try to get from cache first
            cache_key = f'time_summary_{request.user.id}_{period}'
            if (cached_data := cache.get(cache_key)) is not None:
                return Response(cached_data)
            
            # Get filtered time entries
            time_entries, group_by, cache_timeout = self._get_filtered_entries(
                period, request.user)
            
            # Get aggregated data
            response_data = self._get_summary_data(
                time_entries, group_by, period)
            
            # Cache the response
            cache.set(cache_key, response_data, timeout=cache_timeout)
            return Response(response_data)
            
        except Exception as e:
            logger.error(
                f'Error generating time summary: {str(e)}', 
                exc_info=True
            )
            return Response(
                {
                    'error': (
                        'An error occurred while generating '
                        'the time summary'
                    )
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def _get_filtered_entries(self, period: str, user):
        """Filter time entries based on period and user."""
        now = timezone.localtime(timezone.now())
        time_entries = self.get_queryset().filter(user=user)
        
        if period == 'day':
            time_entries = time_entries.filter(date=now.date())
            group_by = 'project__name'
            cache_timeout = 1800  # 30 minutes
        
        elif period == 'week':
            start = now - timezone.timedelta(days=now.weekday())
            time_entries = time_entries.filter(
                date__range=[start.date(), now.date()]
            )
            group_by = 'date'
            cache_timeout = 3600  # 1 hour
        
        elif period == 'month':
            time_entries = time_entries.filter(
                date__year=now.year,
                date__month=now.month
            )
            group_by = 'date'
            cache_timeout = 21600  # 6 hours
        
        else:  # year
            time_entries = time_entries.filter(date__year=now.year)
            group_by = 'date__month'
            cache_timeout = 86400  # 24 hours
        
        return time_entries.only('date', 'duration', 'is_billable'), \
               group_by, cache_timeout
    
    def _get_summary_data(self, time_entries, group_by, period):
        """Generate summary data from filtered time entries."""
        # Calculate aggregations in a single query
        aggregation = time_entries.aggregate(
            total=Sum('duration'),
            billable=Sum('duration', filter=Q(is_billable=True)),
            non_billable=Sum('duration', filter=Q(is_billable=False))
        )
        
        total = float(aggregation['total'] or 0)
        
        # Group and annotate results
        summary = (
            time_entries
            .values(group_by)
            .annotate(
                total_hours=Sum('duration'),
                billable_hours=Sum(
                    'duration', 
                    filter=Q(is_billable=True)
                ),
                non_billable_hours=Sum(
                    'duration', 
                    filter=Q(is_billable=False)
                )
            )
            .order_by(group_by)
        )
        
        return {
            'period': period,
            'total_hours': total,
            'billable_hours': float(aggregation['billable'] or 0),
            'non_billable_hours': float(aggregation['non_billable'] or 0),
            'summary': list(summary)
        }
 

class InvoiceViewSet(viewsets.ModelViewSet):
    queryset = (Invoice.objects
                .select_related('client', 'created_by')
                .prefetch_related('lines')
                .all())
    serializer_class = InvoiceSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['client', 'status', 'currency']

    @action(detail=False, methods=['post'])
    def create_from_time_entries(self, request):
        """
        Create an invoice from a list of time_entry_ids.
        """
        client_id = request.data.get('client_id')
        time_entry_ids = request.data.get('time_entry_ids', [])
        currency = request.data.get('currency')
        issue_date = request.data.get('issue_date')
        invoice = create_invoice_from_time_entries(
            client_id=client_id,
            time_entry_ids=time_entry_ids,
            created_by=request.user,
            currency=currency,
            issue_date=issue_date
        )
        return Response(InvoiceSerializer(invoice).data, status=201)


class InvoiceLineViewSet(viewsets.ModelViewSet):
    queryset = InvoiceLine.objects.select_related('invoice', 'time_entry').all()
    serializer_class = InvoiceLineSerializer
    permission_classes = [IsAuthenticated]


class ScreenshotViewSet(viewsets.ModelViewSet):
    queryset = Screenshot.objects.select_related('user', 'project').all()
    serializer_class = ScreenshotSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]

    def perform_create(self, serializer):
        user = self.request.user
        if not hasattr(user, 'profile') or not user.profile.consent_screenshots:
            raise PermissionError('User has not consented to screenshots.')
        serializer.save(user=user)


class ReportViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    def _get_aggregated_report_data(self, group_by, date_from, date_to):
        qs = TimeEntry.objects.filter(status='APPROVED')
        if date_from:
            qs = qs.filter(start__gte=date_from)
        if date_to:
            qs = qs.filter(end__lte=date_to)

        if group_by == 'user':
            data = qs.values('user').annotate(
                total_hours=Sum(F('duration_seconds')) / 3600.0,
                total_amount=Sum(F('invoice_line__amount'))
            )
        else:
            data = qs.values('project').annotate(
                total_hours=Sum(F('duration_seconds')) / 3600.0,
                total_amount=Sum(F('invoice_line__amount'))
            )
        return data

    def list(self, request):
        """
        Aggregated time report: total_hours, total_amount grouped by project or user. Supports CSV export.
        """
        group_by = request.query_params.get('group_by', 'project')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        data = self._get_aggregated_report_data(group_by, date_from, date_to)

        if request.query_params.get('format') == 'csv':
            response = HttpResponse(content_type='text/csv')
            writer = csv.writer(response)
            writer.writerow(['Group', 'Total Hours', 'Total Amount'])
            for row in data:
                writer.writerow([row.get(group_by), row['total_hours'], row['total_amount']])
            return response
        return Response(list(data))