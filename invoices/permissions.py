from rest_framework import permissions
from django.conf import settings


class IsIssuerOrRecipientOrAdmin(permissions.BasePermission):
    """
    Allow list/retrieve for issuer, recipient, or admin.
    """
    def has_permission(self, request, view):
        # Allow access to list and collection actions like aging_report
        return request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        user = request.user
        return (
            user.is_superuser or
            obj.issuer_id == user.id or
            obj.recipient_id == user.id
        )


class CanCRUDInvoice(permissions.BasePermission):
    """
    Allow create/update/delete to Clients by default, optionally Freelancers if setting enabled.
    """
    def has_permission(self, request, view):
        user = request.user
        allow_freelancer = getattr(settings, 'ALLOW_FREELANCER_INVOICING', False)
        if user.is_superuser:
            return True
        if user.role == 'client':
            return True
        if allow_freelancer and user.role == 'freelancer':
            return True
        return False

    def has_object_permission(self, request, view, obj):
        # Only issuer can update/delete
        user = request.user
        if user.is_superuser:
            return True
        return obj.issuer_id == user.id


class CanSendInvoice(permissions.BasePermission):
    """
    Only issuer can send invoice.
    """
    def has_object_permission(self, request, view, obj):
        user = request.user
        return user.is_superuser or obj.issuer_id == user.id


class CanRecordPayment(permissions.BasePermission):
    """
    Allow payment recording to recipient (payer), issuer, or via webhook (no user).
    """
    def has_object_permission(self, request, view, obj):
        user = request.user
        if not user or not user.is_authenticated:
            # Allow for webhooks (no user)
            return True
        # Allow superuser, invoice issuer, or recipient to record payments
        return (
            user.is_superuser or 
            obj.issuer_id == user.id or 
            obj.recipient_id == user.id
        )
