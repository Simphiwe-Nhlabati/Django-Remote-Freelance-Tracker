from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
from django.utils import timezone
from decimal import Decimal, ROUND_HALF_UP
from accounts.models import ClientProfile
from projects.models import Project, Milestone
try:
    from time_tracking.models import TimeLog
except ImportError:
    TimeLog = None


class InvoiceSequence(models.Model):
    """
    Atomic sequence for invoice numbering, supports per-client override.
    """
    client = models.OneToOneField(ClientProfile, on_delete=models.CASCADE, null=True, blank=True, related_name='invoice_sequence')
    year = models.PositiveIntegerField()
    last_number = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ('client', 'year')

    def __str__(self):
        return f"Sequence for {self.client or 'global'} - {self.year}: {self.last_number}"


class ExchangeRate(models.Model):
    """
    Stores exchange rates for currency conversion.
    """
    base_currency = models.CharField(max_length=3, validators=[RegexValidator(r'^[A-Z]{3}$')])
    target_currency = models.CharField(max_length=3, validators=[RegexValidator(r'^[A-Z]{3}$')])
    rate = models.DecimalField(max_digits=18, decimal_places=8, validators=[MinValueValidator(Decimal('0.00000001'))])
    fetched_at = models.DateTimeField(auto_now_add=True)
    source = models.CharField(max_length=255, blank=True)

    class Meta:
        unique_together = ('base_currency', 'target_currency', 'fetched_at')
        ordering = ['-fetched_at']

    def __str__(self):
        return f"{self.base_currency}->{self.target_currency}: {self.rate} @ {self.fetched_at}"


class Invoice(models.Model):
    """
    Invoice model supporting both client->freelancer and freelancer->client flows.
    """
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('sent', 'Sent'),
        ('partially_paid', 'Partially Paid'),
        ('paid', 'Paid'),
        ('overdue', 'Overdue'),
        ('canceled', 'Canceled'),
    ]
    number = models.CharField(max_length=32, unique=True, db_index=True)
    issuer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='issued_invoices')
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='received_invoices')
    project = models.ForeignKey(Project, on_delete=models.SET_NULL, null=True, blank=True, related_name='invoices')
    milestone = models.ForeignKey(Milestone, on_delete=models.SET_NULL, null=True, blank=True, related_name='invoices')
    timesheet = models.ForeignKey(TimeLog, on_delete=models.SET_NULL, null=True, blank=True, related_name='invoices') if TimeLog else None
    items_from_timesheet = models.BooleanField(default=False)
    issue_date = models.DateField(default=timezone.now)
    due_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    currency = models.CharField(max_length=3, validators=[RegexValidator(r'^[A-Z]{3}$')])
    subtotal = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    tax_total = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    total = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    notes = models.TextField(blank=True)
    pdf = models.FileField(upload_to='invoices/pdfs/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Invoice {self.number} ({self.status})"

    def recalculate_totals(self):
        """
        Recalculate subtotal, tax_total, and total from items.
        """
        subtotal = Decimal('0.00')
        tax_total = Decimal('0.00')
        for item in self.items.all():
            subtotal += item.line_total
            tax_total += item.tax_amount
        self.subtotal = subtotal.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        self.tax_total = tax_total.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        self.total = (self.subtotal + self.tax_total).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        self.save(update_fields=['subtotal', 'tax_total', 'total'])

    @property
    def is_overdue(self):
        return self.status not in ['paid', 'canceled'] and self.due_date < timezone.now().date()

    def apply_payment(self, amount):
        """
        Apply a payment and update status accordingly.
        """
        # Recalculate totals first to ensure we have current amounts
        self.recalculate_totals()
        
        # Calculate total payments including the new amount
        existing_payments = sum(p.amount for p in self.payments.all())
        total_paid = existing_payments + amount
        
        # Update status based on payment amount
        if total_paid >= self.total:
            self.status = 'paid'
        elif total_paid > Decimal('0.00'):
            self.status = 'partially_paid'
        else:
            # Keep current status if no payments
            pass
            
        self.save(update_fields=['status'])

    def lock_editable_fields(self):
        """
        Lock fields after sent, except notes and status.
        """
        # Enforced in serializer/view
        pass


class InvoiceItem(models.Model):
    """
    Line item for an invoice, supports quantity, unit price, tax, and discounts.
    """
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='items')
    description = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.00'))])
    unit_price = models.DecimalField(max_digits=18, decimal_places=2, validators=[MinValueValidator(Decimal('0.00'))])
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))  # percent
    discount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))

    @property
    def line_total(self):
        total = (self.quantity * self.unit_price) - self.discount
        return total.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    @property
    def tax_amount(self):
        return (self.line_total * self.tax_rate / Decimal('100.00')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

    def __str__(self):
        return f"{self.description} ({self.quantity} x {self.unit_price})"


class Payment(models.Model):
    """
    Payment record for an invoice, supports manual and gateway payments.
    """
    METHOD_CHOICES = [
        ('manual', 'Manual'),
        ('stripe', 'Stripe'),
        ('bank', 'Bank Transfer'),
    ]
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField(max_digits=18, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    currency = models.CharField(max_length=3, validators=[RegexValidator(r'^[A-Z]{3}$')])
    method = models.CharField(max_length=20, choices=METHOD_CHOICES)
    transaction_id = models.CharField(max_length=128, blank=True, null=True, db_index=True)
    paid_at = models.DateTimeField(default=timezone.now)
    raw_response = models.JSONField(blank=True, null=True)

    class Meta:
        ordering = ['-paid_at']

    def __str__(self):
        return f"Payment {self.amount} {self.currency} for {self.invoice.number}"


class InvoiceHistory(models.Model):
    """
    Audit log for invoice status changes and edits.
    """
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='history')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    old_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20)
    timestamp = models.DateTimeField(auto_now_add=True)
    reason = models.TextField(blank=True)

    def __str__(self):
        return f"{self.invoice.number}: {self.old_status} -> {self.new_status} by {self.user}"


class InvoiceReminderSchedule(models.Model):
    """
    Optional: Customizable reminder schedule per client or global.
    """
    client = models.OneToOneField(ClientProfile, on_delete=models.CASCADE, null=True, blank=True, related_name='reminder_schedule')
    first_reminder_days = models.PositiveIntegerField(default=1)
    second_reminder_days = models.PositiveIntegerField(default=7)
    final_reminder_days = models.PositiveIntegerField(default=14)
    active = models.BooleanField(default=True)

    def __str__(self):
        return f"Reminder schedule for {self.client or 'global'}"