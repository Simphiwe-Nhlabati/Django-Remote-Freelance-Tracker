from . import views
from django.urls import path

urlpatterns = [
    path('dashboard/client/', views.client_dashboard, name='client_dashboard'),
    path('profile/client/<uuid:user_id>/', views.view_client_profile, name='view_client_profile'),
]