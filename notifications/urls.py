from django.urls import path
from .views import notifications_list_view

app_name = 'notifications'

urlpatterns = [
    path('notifications/list/', notifications_list_view, name='list'),
]
