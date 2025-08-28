import datetime
from rest_framework import serializers
from decimal import Decimal
from .models import (
    Client, Project, Milestone, UserProfile, TimeEntry, Invoice, InvoiceLine, Screenshot
)
from django.contrib.auth import get_user_model
User = get_user_model()


class ClientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = '__all__'


class ProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = '__all__'


class MilestoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = Milestone
        fields = '__all__'


class UserProfileSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    
    class Meta:
        model = UserProfile
        fields = '__all__'


class TimeEntrySerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all())
    milestone = serializers.PrimaryKeyRelatedField(queryset=Milestone.objects.all(), allow_null=True, required=False)
    invoice = serializers.PrimaryKeyRelatedField(queryset=Invoice.objects.all(), allow_null=True, required=False)
    status = serializers.CharField(read_only=True)
    minutes = serializers.IntegerField(read_only=True)
    duration_seconds = serializers.IntegerField(required=False, allow_null=True)

    class Meta:
        model = TimeEntry
        fields = [
            'id', 'user', 'project', 'milestone', 'description', 'start', 'end', 'duration_seconds', 'minutes',
            'billable', 'billed', 'invoice', 'status', 'created_at', 'updated_at'
        ]
        read_only_fields = ['billed', 'invoice', 'created_at', 'updated_at', 'minutes']

    def validate(self, data):
        start = data.get('start')
        end = data.get('end')
        duration_seconds = data.get('duration_seconds')
        if start and end:
            if end <= start:
                raise serializers.ValidationError('End must be after start.')
        if not (start and end) and not duration_seconds:
            raise serializers.ValidationError('Must provide either start/end or duration_seconds.')
        return data


class InvoiceLineSerializer(serializers.ModelSerializer):
    time_entry = serializers.PrimaryKeyRelatedField(queryset=TimeEntry.objects.all())
    
    class Meta:
        model = InvoiceLine
        fields = [
            'id', 'invoice', 'time_entry', 'description', 'quantity_hours', 'rate', 'amount', 'tax_percent'
        ]


class InvoiceSerializer(serializers.ModelSerializer):
    lines = InvoiceLineSerializer(many=True, read_only=True)
    client = serializers.PrimaryKeyRelatedField(queryset=Client.objects.all())
    created_by = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    
    class Meta:
        model = Invoice
        fields = [
            'id', 'client', 'created_by', 'status', 'currency', 'subtotal', 'tax_total', 'total',
            'issued_at', 'paid_at', 'pdf_file', 'created_at', 'updated_at', 'lines'
        ]
        read_only_fields = ['subtotal', 'tax_total', 'total', 'pdf_file', 'created_at', 'updated_at', 'lines']


class ScreenshotSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    project = serializers.PrimaryKeyRelatedField(queryset=Project.objects.all())
    
    class Meta:
        model = Screenshot
        fields = '__all__'
