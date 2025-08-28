from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin
from .models import Client, Project, Milestone, UserProfile, TimeEntry, Invoice, InvoiceLine, Screenshot

@admin.register(Client)
class ClientAdmin(SimpleHistoryAdmin):
    list_display = ('name', 'billing_email', 'currency', 'created_at')
    search_fields = ('name', 'billing_email')

@admin.register(Project)
class ProjectAdmin(SimpleHistoryAdmin):
    list_display = ('name', 'client', 'default_rate', 'currency', 'status')
    search_fields = ('name',)
    list_filter = ('status', 'client')

@admin.register(Milestone)
class MilestoneAdmin(SimpleHistoryAdmin):
    list_display = ('name', 'project', 'rate', 'due_date')
    search_fields = ('name',)
    list_filter = ('project',)

@admin.register(UserProfile)
class UserProfileAdmin(SimpleHistoryAdmin):
    list_display = ('user', 'hourly_rate', 'consent_screenshots', 'timezone')
    search_fields = ('user__username',)

@admin.register(TimeEntry)
class TimeEntryAdmin(SimpleHistoryAdmin):
    list_display = ('user', 'project', 'start', 'end', 'minutes', 'billable', 'billed', 'status')
    search_fields = ('user__username', 'project__name')
    list_filter = ('status', 'billable', 'billed', 'project')

@admin.register(Invoice)
class InvoiceAdmin(SimpleHistoryAdmin):
    list_display = ('id', 'client', 'status', 'currency', 'subtotal', 'tax_total', 'total', 'issued_at', 'paid_at')
    search_fields = ('id', 'client__name')
    list_filter = ('status', 'currency', 'client')

@admin.register(InvoiceLine)
class InvoiceLineAdmin(SimpleHistoryAdmin):
    list_display = ('invoice', 'time_entry', 'description', 'quantity_hours', 'rate', 'amount', 'tax_percent')
    search_fields = ('invoice__id', 'time_entry__id')

@admin.register(Screenshot)
class ScreenshotAdmin(SimpleHistoryAdmin):
    list_display = ('user', 'project', 'timestamp', 'processed', 'created_at')
    search_fields = ('user__username', 'project__name')
    list_filter = ('processed', 'project')
