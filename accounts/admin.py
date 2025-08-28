from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, FreelancerProfile, ClientProfile, UserActivityLog, ResetToken


class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'is_staff', 'is_active')
    list_filter = ('role', 'is_staff', 'is_active')
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Personal info', {'fields': ('first_name', 'last_name', 'email', 'phone_number', 'avatar')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Role', {'fields': ('role',)}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'password1', 'password2', 'role', 'is_staff', 'is_active'),
        }),
    )
    search_fields = ('username', 'email', 'first_name', 'last_name')
    ordering = ('username',)


class FreelancerProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'business_name', 'city', 'country')
    search_fields = ('user__username', 'user__email', 'business_name')


class ClientProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'company_name', 'industry', 'billing_city')
    search_fields = ('user__username', 'user__email', 'company_name')


class UserActivityLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'action', 'description')
    search_fields = ('user__username', 'action')


class ResetTokenAdmin(admin.ModelAdmin):
    list_display = ('user', 'expiry_date', 'used')
    search_fields = ('user__username', 'user__email')


# Register models
admin.site.register(CustomUser, CustomUserAdmin)
admin.site.register(FreelancerProfile, FreelancerProfileAdmin)
admin.site.register(ClientProfile, ClientProfileAdmin)
admin.site.register(UserActivityLog, UserActivityLogAdmin)
admin.site.register(ResetToken, ResetTokenAdmin)
