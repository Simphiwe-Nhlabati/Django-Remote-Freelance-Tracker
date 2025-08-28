from . import views
from django.urls import path

urlpatterns = [
    path('dashboard/freelancer/', views.freelancer_dashboard, name='freelancer_dashboard'),
    path('profile/freelancer/<uuid:user_id>/', views.view_freelancer_profile, name='view_freelancer_profile'),
]