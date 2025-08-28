from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from invoices.views import InvoiceViewSet, PaymentViewSet, ExchangeRateViewSet
from requirements_app.views import (
    RequirementViewSet,
    RequirementSubmissionViewSet,
)
from notifications.views import NotificationViewSet

from accounts.jwt_views import (
    CustomTokenObtainPairView,
    CustomTokenRefreshView,
    LogoutView,
    TokenVerifyView,
    TOTPSetupView,
    TOTPVerifyView,
    AdminOnlyExampleView,
)

router = DefaultRouter()
router.register(r'projects', views.ProjectViewSet)
router.register(r'invitations', views.InvitationViewSet)
router.register(r'requests', views.FreelancerRequestViewSet)
router.register(r'roles', views.RoleViewSet)
router.register(r'milestones', views.MilestoneViewSet)
router.register(r'activities', views.ActivityViewSet)
router.register(r'public/freelancers', views.PublicFreelancerViewSet, basename='public-freelancer')
router.register(r'public/clients', views.PublicClientViewSet, basename='public-client')
router.register(r'public/projects', views.PublicProjectViewSet, basename='public-project')
router.register(r'invoices', InvoiceViewSet, basename='invoice')
router.register(r'payments', PaymentViewSet, basename='payment')
router.register(r'exchange-rates', ExchangeRateViewSet, basename='exchange-rate')
router.register(r'requirements', RequirementViewSet, basename='requirement')
router.register(
    r'requirement-submissions',
    RequirementSubmissionViewSet,
    basename='requirement-submission',
)
router.register(r'notifications', NotificationViewSet, basename='notification')

app_name = 'api_v1'

urlpatterns = [
    path('', include(router.urls)),
    path('auth/token/', CustomTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('auth/token/refresh/', CustomTokenRefreshView.as_view(), name='token_refresh'),
    path('auth/logout/', LogoutView.as_view(), name='auth_logout'),
    path('auth/token/verify/', TokenVerifyView.as_view(), name='token_verify'),
    path('auth/mfa/setup/', TOTPSetupView.as_view(), name='mfa_setup'),
    path('auth/mfa/verify/', TOTPVerifyView.as_view(), name='mfa_verify'),
    path('auth/admin-only/', AdminOnlyExampleView.as_view(), name='admin_only'),
    path('api-auth/', include('rest_framework.urls')),
]