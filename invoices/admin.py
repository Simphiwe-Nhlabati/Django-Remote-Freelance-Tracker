from django.contrib import admin
from .models import Invoice, InvoiceItem, Payment, InvoiceSequence, ExchangeRate, InvoiceHistory, InvoiceReminderSchedule
from .services.pdf import generate_invoice_pdf
from .tasks import send_invoice_email_task

@admin.action(description='Generate PDF for selected invoices')
def generate_pdf(modeladmin, request, queryset):
    for invoice in queryset:
        generate_invoice_pdf(invoice)

@admin.action(description='Send selected invoices by email')
def send_invoice(modeladmin, request, queryset):
    for invoice in queryset:
        send_invoice_email_task.delay(invoice.id)

@admin.action(description='Mark selected invoices as paid')
def mark_paid(modeladmin, request, queryset):
    queryset.update(status='paid')

@admin.action(description='Mark selected invoices as canceled')
def mark_canceled(modeladmin, request, queryset):
    queryset.update(status='canceled')

class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 0

@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ('number', 'issuer', 'recipient', 'status', 'issue_date', 'due_date', 'currency', 'total')
    list_filter = ('status', 'currency', 'issuer', 'recipient')
    search_fields = ('number', 'issuer__username', 'recipient__username')
    inlines = [InvoiceItemInline]
    actions = [generate_pdf, send_invoice, mark_paid, mark_canceled]

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('invoice', 'amount', 'currency', 'method', 'transaction_id', 'paid_at')
    search_fields = ('invoice__number', 'transaction_id')
    list_filter = ('method', 'currency')

@admin.register(InvoiceSequence)
class InvoiceSequenceAdmin(admin.ModelAdmin):
    list_display = ('client', 'year', 'last_number')
    search_fields = ('client__company_name',)

@admin.register(ExchangeRate)
class ExchangeRateAdmin(admin.ModelAdmin):
    list_display = ('base_currency', 'target_currency', 'rate', 'fetched_at', 'source')
    search_fields = ('base_currency', 'target_currency', 'source')
    list_filter = ('base_currency', 'target_currency', 'source')

@admin.register(InvoiceHistory)
class InvoiceHistoryAdmin(admin.ModelAdmin):
    list_display = ('invoice', 'user', 'old_status', 'new_status', 'timestamp')
    search_fields = ('invoice__number', 'user__username')
    list_filter = ('old_status', 'new_status')

@admin.register(InvoiceReminderSchedule)
class InvoiceReminderScheduleAdmin(admin.ModelAdmin):
    list_display = ('client', 'first_reminder_days', 'second_reminder_days', 'final_reminder_days', 'active')
    search_fields = ('client__company_name',)
    list_filter = ('active',)
