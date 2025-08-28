import logging
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.cache import cache
from django.db import transaction, models
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from rest_framework import viewsets, mixins, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.throttling import UserRateThrottle, ScopedRateThrottle

# Check if Celery is available
try:
    from celery import shared_task
    from .tasks import process_recurring_invoices
    CELERY_AVAILABLE = True
except ImportError:
    CELERY_AVAILABLE = False
    process_recurring_invoices = None

from core.decorators import jwt_required, rate_limited, cache_response, class_view_decorator
from .models import Invoice, Payment, ExchangeRate, InvoiceHistory
from .permissions import (
    IsIssuerOrRecipientOrAdmin, CanCRUDInvoice, 
    CanSendInvoice, CanRecordPayment
)
from .serializers import (
    InvoiceSerializer, PaymentSerializer, 
    ExchangeRateSerializer, InvoiceHistorySerializer
)
from .services.pdf import generate_invoice_pdf
from .services.numbering import get_next_invoice_number

# Import Celery tasks with fallback
try:
    from .tasks import generate_pdf_task, send_invoice_email_task, process_recurring_invoices
    CELERY_AVAILABLE = True
except ImportError:
    generate_pdf_task = None
    send_invoice_email_task = None
    process_recurring_invoices = None
    CELERY_AVAILABLE = False

logger = logging.getLogger(__name__)


# Rate limiting configurations
class BurstRateThrottle(UserRateThrottle):
    scope = 'burst'


class SustainedRateThrottle(UserRateThrottle):
    scope = 'sustained'


class InvoiceViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing invoices with JWT authentication, Redis caching, and rate limiting.
    """
    queryset = Invoice.objects.all().select_related(
        'issuer', 'recipient', 'project', 'milestone'
    )
    serializer_class = InvoiceSerializer
    permission_classes = [IsAuthenticated, IsIssuerOrRecipientOrAdmin]
    authentication_classes = [JWTAuthentication]
    throttle_classes = [BurstRateThrottle, SustainedRateThrottle]
    
    def get_queryset(self):
        """
        Get the list of invoices for the current user with caching.
        """
        user = self.request.user
        cache_key = f'user_{user.id}_invoices'
        
        # Try to get from cache first
        cached_data = cache.get(cache_key)
        if cached_data is not None:
            return cached_data
            
        # If not in cache, fetch from database
        if user.is_superuser:
            queryset = self.queryset
        else:
            # Users can see invoices where they are issuer or recipient
            queryset = self.queryset.filter(
                models.Q(issuer=user) | models.Q(recipient=user)
            ).distinct()
        
        # Cache the results
        cache.set(cache_key, queryset, timeout=300)  # 5 minutes
        return queryset

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAuthenticated(), CanCRUDInvoice()]
        elif self.action == 'send':
            return [IsAuthenticated(), CanSendInvoice()]
        elif self.action == 'record_payment':
            return [IsAuthenticated(), CanRecordPayment()]
        return [IsAuthenticated(), IsIssuerOrRecipientOrAdmin()]

    def perform_create(self, serializer):
        with transaction.atomic():
            # Assign invoice number atomically
            number = get_next_invoice_number(serializer.validated_data.get('issuer'))
            serializer.save(number=number)

    @action(detail=True, methods=['post'])
    def send(self, request, pk=None):
        invoice = self.get_object()
        if invoice.status != 'draft':
            return Response({'detail': 'Invoice already sent or not in draft.'}, status=400)
        
        # Generate PDF asynchronously if not exists and Celery is available
        if not invoice.pdf:
            if generate_pdf_task:
                try:
                    generate_pdf_task.delay(invoice.id)
                except Exception as e:
                    # If Celery is not running, try to generate PDF synchronously
                    generate_invoice_pdf(invoice)
            else:
                # No Celery available, generate synchronously
                generate_invoice_pdf(invoice)
        
        # Set status to sent
        invoice.status = 'sent'
        invoice.save(update_fields=['status'])
        
        # Create history
        InvoiceHistory.objects.create(invoice=invoice, user=request.user, old_status='draft', new_status='sent', reason='Sent by issuer')
        
        # Send email asynchronously if Celery is available
        if send_invoice_email_task:
            try:
                send_invoice_email_task.delay(invoice.id)
                message = 'Invoice sent and email queued.'
            except Exception:
                message = 'Invoice sent. Email service unavailable.'
        else:
            message = 'Invoice sent. Email service unavailable.'
            
        return Response({'detail': message}, status=200)

    @action(detail=True, methods=['post'])
    def record_payment(self, request, pk=None):
        invoice = self.get_object()
        serializer = PaymentSerializer(data=request.data, exclude_invoice=True)
        serializer.is_valid(raise_exception=True)
        payment = serializer.save(invoice=invoice)
        invoice.apply_payment(payment.amount)
        InvoiceHistory.objects.create(invoice=invoice, user=request.user, old_status=invoice.status, new_status=invoice.status, reason='Payment recorded')
        return Response(PaymentSerializer(payment).data, status=201)

    @action(detail=False, methods=['get'])
    def aging_report(self, request):
        # Group invoices by age buckets and currency
        # Use self.get_queryset() to respect permissions
        from django.db.models import Sum, F, Value, Case, When, IntegerField
        from django.db.models.functions import Extract
        import datetime
        today = datetime.date.today()
        buckets = [(0, 30), (31, 60), (61, 90), (91, 10000)]
        report = {}
        
        # Get accessible invoices for this user
        accessible_invoices = self.get_queryset()
        
        # Use date arithmetic that works with PostgreSQL
        for currency in accessible_invoices.values_list('currency', flat=True).distinct():
            report[currency] = {}
            for start, end in buckets:
                invoices = accessible_invoices.filter(
                    currency=currency, 
                    status__in=['sent', 'partially_paid', 'overdue']
                )
                
                # Calculate days between today and issue_date
                # Filter by date ranges instead of using age annotation
                from datetime import timedelta
                
                if end == 10000:  # Last bucket is 91+
                    cutoff_date = today - timedelta(days=start)
                    invoices = invoices.filter(issue_date__lte=cutoff_date)
                else:
                    start_date = today - timedelta(days=end)
                    end_date = today - timedelta(days=start)
                    invoices = invoices.filter(
                        issue_date__gte=start_date,
                        issue_date__lte=end_date
                    )
                
                total = invoices.aggregate(total=Sum('total'))['total'] or Decimal('0.00')
                report[currency][f'{start}-{end}' if end != 10000 else f'{start}+'] = str(total)
        
        return Response(report)


class PaymentViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing payments with JWT authentication and rate limiting.
    """
    queryset = Payment.objects.all().select_related('invoice')
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated, CanRecordPayment]
    authentication_classes = [JWTAuthentication]
    throttle_classes = [BurstRateThrottle]
    
    @cache_response(timeout=300, key_func='get_cache_key')
    def retrieve(self, request, *args, **kwargs):
        """Retrieve a payment with caching."""
        return super().retrieve(request, *args, **kwargs)
    
    def get_cache_key(self):
        """Generate cache key for payment retrieval."""
        return f'payment_{self.kwargs["pk"]}'

    def perform_create(self, serializer):
        """
        Create a new payment with additional validation and cache invalidation.
        """
        with transaction.atomic():
            payment = serializer.save(recorded_by=self.request.user)
            
            # Invalidate related caches
            cache.delete(f'invoice_{payment.invoice.id}_payments')
            cache.delete(f'user_{payment.invoice.issuer.id}_invoices')
            cache.delete(f'user_{payment.invoice.recipient.id}_invoices')
            
            # Send payment confirmation email
            if CELERY_AVAILABLE and send_invoice_email_task:
                send_invoice_email_task.delay(
                    payment.invoice.id, 
                    notification_type='payment_received'
                )


class ExchangeRateViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for retrieving exchange rates with caching.
    ReadOnly because rates should be updated via management commands.
    """
    queryset = ExchangeRate.objects.all()
    serializer_class = ExchangeRateSerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [JWTAuthentication]
    throttle_classes = [SustainedRateThrottle]
    
    @cache_response(timeout=3600)  # Cache for 1 hour
    def list(self, request, *args, **kwargs):
        """List all exchange rates with caching."""
        return super().list(request, *args, **kwargs)
    
    @cache_response(timeout=3600)  # Cache for 1 hour
    def retrieve(self, request, *args, **kwargs):
        """Retrieve an exchange rate with caching."""
        return super().retrieve(request, *args, **kwargs)


class InvoiceHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for retrieving invoice history/audit logs.
    """
    serializer_class = InvoiceHistorySerializer
    permission_classes = [IsAuthenticated]
    authentication_classes = [JWTAuthentication]
    throttle_classes = [SustainedRateThrottle]
    
    def get_queryset(self):
        """
        Get history entries for invoices the user has access to.
        """
        user = self.request.user
        cache_key = f'user_{user.id}_invoice_history'
        
        # Try to get from cache first
        cached_data = cache.get(cache_key)
        if cached_data is not None:
            return cached_data
            
        if user.is_superuser:
            queryset = InvoiceHistory.objects.all()
        else:
            queryset = InvoiceHistory.objects.filter(
                models.Q(invoice__issuer=user) | 
                models.Q(invoice__recipient=user)
            ).distinct()
        
        # Cache the results for a shorter time as history is time-sensitive
        cache.set(cache_key, queryset, timeout=60)  # 1 minute
        return queryset


@method_decorator(rate_limited(rate='1/h'), name='post')  # Allow once per hour at most
class ProcessRecurringInvoicesView(APIView):
    """
    API endpoint to manually trigger processing of recurring invoices.
    In production, this would be called by a scheduled task.
    """
    permission_classes = [IsAuthenticated]
    authentication_classes = [JWTAuthentication]
    throttle_classes = [SustainedRateThrottle]
    
    def post(self, request, format=None):
        """Process recurring invoices."""
        if not request.user.is_staff:
            return Response(
                {'detail': 'Only staff users can process recurring invoices.'},
                status=status.HTTP_403_FORBIDDEN
            )
            
        if not CELERY_AVAILABLE or not process_recurring_invoices:
            return Response(
                {'detail': 'Recurring invoice processing is not available.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
            
        try:
            # Run the task asynchronously
            result = process_recurring_invoices.delay()
            return Response(
                {'task_id': str(result), 'status': 'Processing started'},
                status=status.HTTP_202_ACCEPTED
            )
        except Exception as e:
            logger.error(f'Error processing recurring invoices: {e}', exc_info=True)
            return Response(
                {'detail': 'Failed to process recurring invoices.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
