from django.urls import path
from . import views

app_name = 'projects'

urlpatterns = [
    # Project URLs
    path('project/list/', views.ProjectListView.as_view(), name='project_list'),
    path('project/create/', views.ProjectCreateView.as_view(), name='project_create'),
    path('project/<uuid:pk>/detail/', views.ProjectDetailView.as_view(), name='project_detail'),
    path('project/<uuid:pk>/update/', views.ProjectUpdateView.as_view(), name='project_update'),
    path('project/<uuid:pk>/delete/', views.ProjectDeleteView.as_view(), name='project_delete'),
    path('project/freelancers/list/', views.FreelancerProjectListView.as_view(), name='project_freelancers_list'),
    
    # Milestone URLs
    path('<uuid:project_id>/milestones/add/', views.MilestoneCreateView.as_view(), name='milestone_create'),
    path('milestones/<uuid:pk>/update/', views.MilestoneUpdateView.as_view(), name='milestone_update'),
    path('milestones/<uuid:pk>/delete/', views.MilestoneDeleteView.as_view(), name='milestone_delete'),
    
    # Role URLs
    path('<uuid:project_id>/roles/add/', views.RoleCreateView.as_view(), name='role_create'),
    path('roles/<uuid:pk>/update/', views.RoleUpdateView.as_view(), name='role_update'),
    path('roles/<uuid:pk>/delete/', views.RoleDeleteView.as_view(), name='role_delete'),
    
    # Invitation URLs
    path('<uuid:project_id>/invitations/create/', views.InvitationCreateView.as_view(), name='invitation_create'),
    path('invitations/list/', views.InvitationListView.as_view(), name='invitation_list'),
    path('invitations/<uuid:pk>/accept/', views.accept_invitation, name='accept_invitation'),
    path('invitations/<uuid:pk>/decline/', views.decline_invitation, name='decline_invitation'),
    
    # Freelancer Request URLs
    path('<uuid:project_id>/requests/list/', views.FreelancerRequestListView.as_view(), name='project_requests'),
    path('<uuid:project_id>/requests/create/', views.FreelancerRequestCreateView.as_view(), name='request_create'),
    path('requests/list/', views.FreelancerRequestListView.as_view(), name='request_list'),
    path('requests/<uuid:pk>/accept/', views.accept_request, name='accept_request'),
    path('requests/<uuid:pk>/decline/', views.decline_request, name='decline_request'),
    path('requests/<uuid:pk>/cancel/', views.cancel_request, name='cancel_request'),
]