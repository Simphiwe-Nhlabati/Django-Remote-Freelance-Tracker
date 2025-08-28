from rest_framework import serializers
from django.conf import settings
from django.utils import timezone
from decimal import Decimal
from .models import (
    Invoice, InvoiceItem, Payment, ExchangeRate, InvoiceHistory, InvoiceReminderSchedule
)
from accounts.models import CustomUser
from projects.models import Project, Milestone
try:
    from time_tracking.models import TimeLog
except ImportError:
    TimeLog = None


class InvoiceItemSerializer(serializers.ModelSerializer):
    line_total = serializers.DecimalField(max_digits=18, decimal_places=2, read_only=True)
    tax_amount = serializers.DecimalField(max_digits=18, decimal_places=2, read_only=True)

    class Meta:
        model = InvoiceItem
        fields = [
            'id', 'description', 'quantity', 'unit_price', 'tax_rate', 'discount', 'line_total', 'tax_amount'
        ]

    def validate_quantity(self, value):
        if value < 0:
            raise serializers.ValidationError("Quantity cannot be negative.")
        return value

    def validate_unit_price(self, value):
        if value < 0:
            raise serializers.ValidationError("Unit price cannot be negative.")
        return value

    def validate_discount(self, value):
        if value < 0:
            raise serializers.ValidationError("Discount cannot be negative.")
        return value


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            'id', 'invoice', 'amount', 'currency', 'method', 'transaction_id', 'paid_at', 'raw_response'
        ]
        read_only_fields = ['id', 'paid_at', 'raw_response']

    def __init__(self, *args, **kwargs):
        # Check if we're in a context where invoice should be excluded (like record_payment)
        exclude_invoice = kwargs.pop('exclude_invoice', False)
        super().__init__(*args, **kwargs)
        if exclude_invoice:
            self.fields.pop('invoice', None)

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Payment amount must be positive.")
        return value


class ExchangeRateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExchangeRate
        fields = [
            'id', 'base_currency', 'target_currency', 'rate', 'fetched_at', 'source'
        ]
        read_only_fields = ['id', 'fetched_at']


class InvoiceHistorySerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField()
    class Meta:
        model = InvoiceHistory
        fields = [
            'id', 'invoice', 'user', 'old_status', 'new_status', 'timestamp', 'reason'
        ]
        read_only_fields = ['id', 'timestamp']


class InvoiceReminderScheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceReminderSchedule
        fields = [
            'id', 'client', 'first_reminder_days', 'second_reminder_days', 'final_reminder_days', 'active'
        ]


class InvoiceSerializer(serializers.ModelSerializer):
    items = InvoiceItemSerializer(many=True)
    payments = PaymentSerializer(many=True, read_only=True)
    history = InvoiceHistorySerializer(many=True, read_only=True)
    issuer = serializers.PrimaryKeyRelatedField(queryset=CustomUser.objects.all())
    recipient = serializers.PrimaryKeyRelatedField(queryset=CustomUser.objects.all())
    project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all(), required=False, allow_null=True)
    milestone = serializers.PrimaryKeyRelatedField(queryset=Milestone.objects.all(), required=False, allow_null=True)
    pdf = serializers.FileField(read_only=True)
    subtotal = serializers.DecimalField(max_digits=18, decimal_places=2, read_only=True)
    tax_total = serializers.DecimalField(max_digits=18, decimal_places=2, read_only=True)
    total = serializers.DecimalField(max_digits=18, decimal_places=2, read_only=True)
    number = serializers.CharField(read_only=True)
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only add timesheet field if TimeLog is available
        if TimeLog:
            self.fields['timesheet'] = serializers.PrimaryKeyRelatedField(
                queryset=TimeLog.objects.all(), required=False, allow_null=True
            )

    class Meta:
        model = Invoice
        fields = [
            'id', 'number', 'issuer', 'recipient', 'project', 'milestone', 'items_from_timesheet',
            'issue_date', 'due_date', 'status', 'currency', 'subtotal', 'tax_total', 'total', 'notes', 'pdf',
            'created_at', 'updated_at', 'items', 'payments', 'history'
        ]
        read_only_fields = ['id', 'number', 'subtotal', 'tax_total', 'total', 'pdf', 'created_at', 'updated_at', 'payments', 'history']
    
    def get_fields(self):
        fields = super().get_fields()
        # Conditionally add timesheet to fields list
        if TimeLog and 'timesheet' not in self.Meta.fields:
            fields_list = list(self.Meta.fields)
            # Insert timesheet after milestone
            milestone_index = fields_list.index('milestone')
            fields_list.insert(milestone_index + 1, 'timesheet')
            self.Meta.fields = fields_list
        return fields

    def validate(self, data):
        # Enforce business rules
        if data.get('due_date') and data['due_date'] < data.get('issue_date', timezone.now().date()):
            raise serializers.ValidationError({"due_date": "Due date cannot be before issue date."})
        if data.get('currency') and len(data['currency']) != 3:
            raise serializers.ValidationError({"currency": "Currency must be a 3-letter ISO code."})
        return data

    def create(self, validated_data):
        items_data = validated_data.pop('items', [])
        invoice = Invoice.objects.create(**validated_data)
        for item_data in items_data:
            InvoiceItem.objects.create(invoice=invoice, **item_data)
        invoice.recalculate_totals()
        return invoice

    def update(self, instance, validated_data):
        # Lock fields if sent/paid/overdue/canceled
        if instance.status in ['sent', 'paid', 'overdue', 'canceled']:
            locked_fields = {'issuer', 'recipient', 'project', 'milestone', 'currency', 'items_from_timesheet', 'issue_date', 'due_date'}
            for field in locked_fields:
                if field in validated_data:
                    validated_data.pop(field)
        items_data = validated_data.pop('items', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if items_data is not None:
            instance.items.all().delete()
            for item_data in items_data:
                InvoiceItem.objects.create(invoice=instance, **item_data)
        instance.recalculate_totals()
        return instance