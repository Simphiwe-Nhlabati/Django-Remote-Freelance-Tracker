from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from django.urls import reverse_lazy, reverse
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.conf import settings
import logging
from functools import wraps


# JWT Authentication
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import authentication_classes, permission_classes
from rest_framework.response import Response
from rest_framework import status

# Rate limiting
from django_ratelimit.decorators import ratelimit
from django.utils.decorators import method_decorator

from accounts.decorators import client_required, freelancer_required, role_required
from accounts.models import ClientProfile, FreelancerProfile
from .models import Project, Invitation, FreelancerRequest, Role, Milestone, Activity
from .forms import ProjectForm, MilestoneForm, RoleForm, InvitationForm, FreelancerRequestForm
# from .tasks import update_project_status, send_project_notification

logger = logging.getLogger(__name__)

# Cache timeouts (in seconds)
PROJECT_CACHE_TIMEOUT = 60 * 15  # 15 minutes
MILESTONE_CACHE_TIMEOUT = 60 * 30  # 30 minutes
INVITATION_CACHE_TIMEOUT = 60 * 60  # 1 hour

# Rate limits
PROJECT_LIST_RATE = '100/h'
PROJECT_DETAIL_RATE = '200/h'
PROJECT_CREATE_RATE = '10/h'
PROJECT_UPDATE_RATE = '30/h'
PROJECT_DELETE_RATE = '10/h'


def jwt_required(view_func):
    """Decorator to enforce JWT authentication."""
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        return authentication_classes([JWTAuthentication])(
            permission_classes([IsAuthenticated])(view_func)
        )(request, *args, **kwargs)
    return _wrapped_view


class ProjectListView(LoginRequiredMixin, ListView):
    """View for listing projects with caching and rate limiting."""
    model = Project
    template_name = 'projects/project_list.html'
    context_object_name = 'projects'
    
    @method_decorator(ratelimit(key='user_or_ip', rate=PROJECT_LIST_RATE, method=['GET']))
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)
    
    def get_queryset(self):
        user = self.request.user
        cache_key = f'user_{user.id}_projects'
        
        # Try to get from cache
        cached_projects = cache.get(cache_key)
        if cached_projects is not None:
            logger.debug(f'Cache hit for {cache_key}')
            return cached_projects
            
        logger.debug(f'Cache miss for {cache_key}, querying database')
        
        # Database query
        if getattr(user, 'role', None) == 'client':
            client_profile = ClientProfile.objects.filter(user=user).first()
            projects = (
                Project.objects.filter(client=client_profile)
                .select_related('client__user')
                .prefetch_related('roles', 'milestones')
                .order_by('-created_at')
            )
        else:
            # Freelancer view - only show projects they're part of
            projects = (
                Project.objects.filter(roles__freelancer__user=user)
                .select_related('client__user')
                .prefetch_related('roles', 'milestones')
                .distinct()
                .order_by('-created_at')
            )
        
        # Cache the result
        cache.set(cache_key, projects, timeout=PROJECT_CACHE_TIMEOUT)
        return projects


class ProjectDetailView(LoginRequiredMixin, DetailView):
    """View for displaying project details with caching and rate limiting."""
    model = Project
    template_name = 'projects/project_detail.html'
    context_object_name = 'project'
    
    @method_decorator(ratelimit(key='user_or_ip', rate=PROJECT_DETAIL_RATE, method=['GET']))
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)
    
    def get_object(self, queryset=None):
        project_id = self.kwargs.get('pk')
        cache_key = f'project_{project_id}'
        
        # Try to get from cache
        project = cache.get(cache_key)
        if project is not None:
            logger.debug(f'Cache hit for {cache_key}')
            return project
            
        logger.debug(f'Cache miss for {cache_key}, querying database')
        
        # Database query with related data
        project = get_object_or_404(
            Project.objects.select_related('client__user')
                          .prefetch_related('milestones', 'roles__freelancer__user'),
            pk=project_id
        )
        
        # Check permissions: allow client owner or assigned freelancer
        user = self.request.user
        is_client_owner = ClientProfile.objects.filter(user=user, id=project.client_id).exists()
        is_assigned_freelancer = Role.objects.filter(project=project, freelancer__user=user).exists()
        if not (is_client_owner or is_assigned_freelancer):
            messages.error(self.request, 'You do not have access to this project.')
            raise PermissionDenied
        
        # Cache the result
        cache.set(cache_key, project, timeout=PROJECT_CACHE_TIMEOUT)
        return project
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        project = self.get_object()
        
        # Add milestones to context
        context['milestones'] = Milestone.objects.filter(project=project).order_by('due_date')
        
        # Add roles to context
        context['roles'] = Role.objects.filter(project=project)
        
        # Add activities to context
        context['activities'] = Activity.objects.filter(project=project).order_by('-created_at')[:10]
        
        # Check if the user is the client owner of the project
        user = self.request.user
        is_client = ClientProfile.objects.filter(user=user, id=project.client_id).exists()
        context['is_client_owner'] = is_client
        
        # Check if the user is a freelancer in the project
        freelancer_profile = FreelancerProfile.objects.filter(user=user).first()
        context['is_freelancer'] = bool(freelancer_profile) and (
            Role.objects.filter(project=project, freelancer=freelancer_profile).exists()
        )
        
        return context


class ProjectCreateView(LoginRequiredMixin, CreateView):
    """View for creating a new project with rate limiting and JWT auth."""
    model = Project
    form_class = ProjectForm
    template_name = 'projects/project_form.html'
    success_url = reverse_lazy('client_dashboard')
    
    @method_decorator(ratelimit(key='user', rate=PROJECT_CREATE_RATE, method=['POST']))
    @method_decorator(transaction.atomic)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)
        
    def form_valid(self, form):
        try:
            # Set the client to the current user's client profile
            form.instance.client = self.request.user.client
            response = super().form_valid(form)
            
            # Invalidate cache
            cache_key = f'user_{self.request.user.id}_projects'
            cache.delete(cache_key)
            
            # Log the action
            Activity.objects.create(
                project=self.object,
                actor=self.request.user,
                action_type='PROJECT_CREATED',
                description=f'Project {self.object.title} was created.'
            )
            
            messages.success(self.request, 'Project created successfully!')
            return response
            
        except ClientProfile.DoesNotExist:
            messages.error(self.request, 'You must have a client profile to create a project.')
            return redirect('home_view')


class ProjectUpdateView(LoginRequiredMixin, UpdateView):
    """View for updating an existing project."""
    model = Project
    form_class = ProjectForm
    template_name = 'projects/project_form.html'
    
    def get_success_url(self):
        return reverse_lazy('projects:project_detail', kwargs={'pk': self.object.pk})
    
    def dispatch(self, request, *args, **kwargs):
        # Check if the user is the client owner of the project
        project = self.get_object()
        try:
            client_profile = request.user.client
        except ClientProfile.DoesNotExist:
            client_profile = None
        if not client_profile or project.client_id != client_profile.id:
            messages.error(request, 'You do not have permission to edit this project.')
            return redirect('projects:project_detail', pk=project.pk)
        
        return super().dispatch(request, *args, **kwargs)
    
    def form_valid(self, form):
        messages.success(self.request, 'Project updated successfully!')
        return super().form_valid(form)


class ProjectDeleteView(LoginRequiredMixin, DeleteView):
    """View for deleting a project."""
    model = Project
    template_name = 'projects/project_confirm_delete.html'
    success_url = reverse_lazy('projects:project_list')
    
    def dispatch(self, request, *args, **kwargs):
        # Check if the user is the client owner of the project
        project = self.get_object()
        try:
            client_profile = request.user.client
        except ClientProfile.DoesNotExist:
            client_profile = None
        if not client_profile or project.client_id != client_profile.id:
            messages.error(request, 'You do not have permission to delete this project.')
            return redirect('projects:project_detail', pk=project.pk)
        
        return super().dispatch(request, *args, **kwargs)
    
    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Project deleted successfully!')
        return super().delete(request, *args, **kwargs)
    
    
class FreelancerProjectListView(LoginRequiredMixin, ListView):
    """View freelancers that are part of a project."""
    model = Project
    template_name = 'projects/project_list.html'
    context_object_name = 'projects'
    
    def get_queryset(self):
        user = self.request.user
        return Project.objects.filter(roles__freelancer__user=user).distinct()
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['is_freelancer'] = True
        return context


# Milestone Views
class MilestoneCreateView(LoginRequiredMixin, CreateView):
    """View for creating a new milestone."""
    model = Milestone
    form_class = MilestoneForm
    template_name = 'projects/milestone_form.html'
    
    def dispatch(self, request, *args, **kwargs):
        # Get the project and check if the user is the client owner
        self.project = get_object_or_404(Project, pk=self.kwargs['project_id'])
        try:
            client_profile = request.user.client
        except ClientProfile.DoesNotExist:
            client_profile = None
        if not client_profile or self.project.client_id != client_profile.id:
            messages.error(request, 'You do not have permission to add milestones to this project.')
            return redirect('projects:project_detail', pk=self.project.pk)
        
        return super().dispatch(request, *args, **kwargs)
    
    def form_valid(self, form):
        form.instance.project = self.project
        
        # Create activity record
        Activity.objects.create(
            project=self.project,
            actor=self.request.user,
            action_type='MILESTONE_CREATED',
            description=f'Milestone "{form.instance.title}" was created.'
        )
        
        messages.success(self.request, 'Milestone added successfully!')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['project'] = self.project
        context['is_update'] = False
        return context
    
    def get_success_url(self):
        return reverse('projects:project_detail', kwargs={'pk': self.project.pk})


class MilestoneUpdateView(LoginRequiredMixin, UpdateView):
    """View for updating an existing milestone."""
    model = Milestone
    form_class = MilestoneForm
    template_name = 'projects/milestone_form.html'
    
    def dispatch(self, request, *args, **kwargs):
        # Get the milestone and check if the user is the client owner of the project
        milestone = self.get_object()
        try:
            client_profile = request.user.client
        except ClientProfile.DoesNotExist:
            client_profile = None
        if not client_profile or milestone.project.client_id != client_profile.id:
            messages.error(request, 'You do not have permission to edit this milestone.')
            return redirect('projects:project_detail', pk=milestone.project.pk)
        
        return super().dispatch(request, *args, **kwargs)
    
    def form_valid(self, form):
        # Create activity record
        Activity.objects.create(
            project=self.get_object().project,
            actor=self.request.user,
            action_type='MILESTONE_UPDATED',
            description=f'Milestone "{form.instance.title}" was updated.'
        )
        
        messages.success(self.request, 'Milestone updated successfully!')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['project'] = self.get_object().project
        context['is_update'] = True
        return context
    
    def get_success_url(self):
        return reverse('projects:project_detail', kwargs={'pk': self.get_object().project.pk})


class MilestoneDeleteView(LoginRequiredMixin, DeleteView):
    """View for deleting a milestone."""
    model = Milestone
    template_name = 'projects/milestone_confirm_delete.html'
    
    def dispatch(self, request, *args, **kwargs):
        # Get the milestone and check if the user is the client owner of the project
        milestone = self.get_object()
        try:
            client_profile = request.user.client
        except ClientProfile.DoesNotExist:
            client_profile = None
        if not client_profile or milestone.project.client_id != client_profile.id:
            messages.error(request, 'You do not have permission to delete this milestone.')
            return redirect('projects:project_detail', pk=milestone.project.pk)
        
        return super().dispatch(request, *args, **kwargs)
    
    def delete(self, request, *args, **kwargs):
        milestone = self.get_object()
        project = milestone.project
        
        # Create activity record
        Activity.objects.create(
            project=project,
            actor=request.user,
            action_type='MILESTONE_UPDATED',
            description=f'Milestone "{milestone.title}" was deleted.'
        )
        
        messages.success(request, 'Milestone deleted successfully!')
        return super().delete(request, *args, **kwargs)
    
    def get_success_url(self):
        return reverse('projects:project_detail', kwargs={'pk': self.get_object().project.pk})


# Role Views
class RoleCreateView(LoginRequiredMixin, CreateView):
    """View for creating a new role."""
    model = Role
    form_class = RoleForm
    template_name = 'projects/role_form.html'
    
    def dispatch(self, request, *args, **kwargs):
        # Get the project and check if the user is the client owner
        self.project = get_object_or_404(Project, pk=self.kwargs['project_id'])
        try:
            client_profile = request.user.client
        except ClientProfile.DoesNotExist:
            client_profile = None
        if not client_profile or self.project.client_id != client_profile.id:
            messages.error(request, 'You do not have permission to add roles to this project.')
            return redirect('projects:project_detail', pk=self.project.pk)
        
        return super().dispatch(request, *args, **kwargs)
    
    def form_valid(self, form):
        form.instance.project = self.project
        
        # Create activity record
        Activity.objects.create(
            project=self.project,
            actor=self.request.user,
            action_type='ROLE_ASSIGNED',
            description=f'{form.instance.freelancer.user.get_full_name()} was assigned the role of {form.instance.get_name_display()}.'
        )
        
        messages.success(self.request, 'Team member added successfully!')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['project'] = self.project
        context['is_update'] = False
        return context
    
    def get_success_url(self):
        return reverse('projects:project_detail', kwargs={'pk': self.project.pk})


class RoleUpdateView(LoginRequiredMixin, UpdateView):
    """View for updating an existing role."""
    model = Role
    form_class = RoleForm
    template_name = 'projects/role_form.html'
    
    def dispatch(self, request, *args, **kwargs):
        # Get the role and check if the user is the client owner of the project
        role = self.get_object()
        try:
            client_profile = request.user.client
        except ClientProfile.DoesNotExist:
            client_profile = None
        if not client_profile or role.project.client_id != client_profile.id:
            messages.error(request, 'You do not have permission to edit this role.')
            return redirect('projects:project_detail', pk=role.project.pk)
        
        return super().dispatch(request, *args, **kwargs)
    
    def form_valid(self, form):
        # Create activity record
        Activity.objects.create(
            project=self.get_object().project,
            actor=self.request.user,
            action_type='ROLE_UPDATED',
            description=f'{form.instance.freelancer.user.get_full_name()}\'s role was updated to {form.instance.get_name_display()}.'
        )
        
        messages.success(self.request, 'Team member role updated successfully!')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['project'] = self.get_object().project
        context['is_update'] = True
        return context
    
    def get_success_url(self):
        return reverse('projects:project_detail', kwargs={'pk': self.get_object().project.pk})


class RoleDeleteView(LoginRequiredMixin, DeleteView):
    """View for deleting a role."""
    model = Role
    template_name = 'projects/role_confirm_delete.html'
    
    def dispatch(self, request, *args, **kwargs):
        # Get the role and check if the user is the client owner of the project
        role = self.get_object()
        try:
            client_profile = request.user.client
        except ClientProfile.DoesNotExist:
            client_profile = None
        if not client_profile or role.project.client_id != client_profile.id:
            messages.error(request, 'You do not have permission to remove this team member.')
            return redirect('projects:project_detail', pk=role.project.pk)
        
        return super().dispatch(request, *args, **kwargs)
    
    def delete(self, request, *args, **kwargs):
        role = self.get_object()
        project = role.project
        freelancer_name = role.freelancer.user.get_full_name()
        role_name = role.get_name_display()
        
        # Create activity record
        Activity.objects.create(
            project=project,
            actor=request.user,
            action_type='ROLE_REMOVED',
            description=f'{freelancer_name} was removed from the role of {role_name}.'
        )
        
        messages.success(request, 'Team member removed successfully!')
        return super().delete(request, *args, **kwargs)
    
    def get_success_url(self):
        return reverse('projects:project_detail', kwargs={'pk': self.get_object().project.pk})


# Invitation Views
class InvitationCreateView(LoginRequiredMixin, CreateView):
    """View for creating a new invitation."""
    model = Invitation
    form_class = InvitationForm
    template_name = 'projects/invitation_form.html'
    
    def dispatch(self, request, *args, **kwargs):
        # Get the project and check if the user is the client owner
        self.project = get_object_or_404(Project, pk=self.kwargs['project_id'])
        try:
            self.client_profile = request.user.client
        except ClientProfile.DoesNotExist:
            self.client_profile = None
        if not self.client_profile or self.project.client_id != self.client_profile.id:
            messages.error(request, 'You do not have permission to send invitations for this project.')
            return redirect('projects:project_detail', pk=self.project.pk)
        
        return super().dispatch(request, *args, **kwargs)
    
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['project'] = self.project
        kwargs['client'] = self.client_profile
        return kwargs
    
    def form_valid(self, form):
        # Create activity record
        Activity.objects.create(
            project=self.project,
            actor=self.request.user,
            action_type='INVITATION_SENT',
            description=f'Invitation sent to {form.instance.freelancer.user.get_full_name()}.'
        )
        
        messages.success(self.request, 'Invitation sent successfully!')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['project'] = self.project
        return context
    
    def get_success_url(self):
        return reverse('projects:project_detail', kwargs={'pk': self.project.pk})


class InvitationListView(LoginRequiredMixin, ListView):
    """View for listing invitations."""
    model = Invitation
    template_name = 'projects/invitations_list.html'
    context_object_name = 'invitations'
    
    def get_queryset(self):
        user = self.request.user
        client_profile = ClientProfile.objects.filter(user=user).first()
        if client_profile:
            return Invitation.objects.filter(client=client_profile).select_related('project', 'freelancer__user')
        freelancer_profile = FreelancerProfile.objects.filter(user=user).first()
        if freelancer_profile:
            return Invitation.objects.filter(freelancer=freelancer_profile).select_related('project', 'client__user')
        return Invitation.objects.none()
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        
        # Check if the user is a client or freelancer
        context['is_client'] = hasattr(user, 'client')
        context['is_freelancer'] = hasattr(user, 'freelancer')
        
        return context


@role_required('freelancer')
@login_required
def accept_invitation(request, pk):
    """View for accepting an invitation."""
    invitation = get_object_or_404(Invitation, pk=pk)
    
    # Check if the user is the freelancer who received the invitation
    try:
        freelancer_profile = request.user.freelancer
    except FreelancerProfile.DoesNotExist:
        freelancer_profile = None
    if not freelancer_profile or invitation.freelancer_id != freelancer_profile.id:
        messages.error(request, 'You do not have permission to accept this invitation.')
        return redirect('projects:invitation_list')
    
    # Check if the invitation is still pending
    if invitation.status != 'PENDING':
        messages.error(request, 'This invitation is no longer pending.')
        return redirect('projects:invitation_list')
    
    # Update invitation status
    invitation.status = 'ACCEPTED'
    invitation.save()
    
    # Create a new role for the freelancer in the project
    Role.objects.create(
        project=invitation.project,
        freelancer=invitation.freelancer,
        name='DEVELOPER'  # Default role, can be changed later
    )
    
    # Create activity record
    Activity.objects.create(
        project=invitation.project,
        actor=request.user,
        action_type='INVITATION_ACCEPTED',
        description=f'{request.user.get_full_name()} accepted the invitation to join the project.'
    )
    
    messages.success(request, 'Invitation accepted successfully!')
    return redirect('projects:project_detail', pk=invitation.project.pk)


@role_required('freelancer')
@login_required
def decline_invitation(request, pk):
    """View for declining an invitation."""
    invitation = get_object_or_404(Invitation, pk=pk)
    
    # Check if the user is the freelancer who received the invitation
    try:
        freelancer_profile = request.user.freelancer
    except FreelancerProfile.DoesNotExist:
        freelancer_profile = None
    if not freelancer_profile or invitation.freelancer_id != freelancer_profile.id:
        messages.error(request, 'You do not have permission to decline this invitation.')
        return redirect('projects:invitation_list')
    
    # Check if the invitation is still pending
    if invitation.status != 'PENDING':
        messages.error(request, 'This invitation is no longer pending.')
        return redirect('projects:invitation_list')
    
    # Update invitation status
    invitation.status = 'DECLINED'
    invitation.save()
    
    # Create activity record
    Activity.objects.create(
        project=invitation.project,
        actor=request.user,
        action_type='INVITATION_DECLINED',
        description=f'{request.user.get_full_name()} declined the invitation to join the project.'
    )
    
    messages.success(request, 'Invitation declined successfully!')
    return redirect('projects:invitation_list')


# Freelancer Request Views
class FreelancerRequestCreateView(LoginRequiredMixin, CreateView):
    """View for creating a new freelancer request."""
    model = FreelancerRequest
    form_class = FreelancerRequestForm
    template_name = 'projects/freelancer_request_form.html'
    
    def dispatch(self, request, *args, **kwargs):
        # Get the project
        self.project = get_object_or_404(Project, pk=self.kwargs['project_id'])
        
        # Check if the user is a freelancer
        try:
            self.freelancer_profile = request.user.freelancer
        except FreelancerProfile.DoesNotExist:
            self.freelancer_profile = None
        if not self.freelancer_profile:
            messages.error(request, 'You must have a freelancer profile to request to join a project.')
            return redirect('projects:project_detail', pk=self.project.pk)
        
        # Check if the freelancer is already part of the project
        if Role.objects.filter(project=self.project, freelancer=self.freelancer_profile).exists():
            messages.error(request, 'You are already a member of this project.')
            return redirect('projects:project_detail', pk=self.project.pk)
        
        # Check if the freelancer has already sent a request for this project
        if FreelancerRequest.objects.filter(project=self.project, freelancer=self.freelancer_profile).exists():
            messages.error(request, 'You have already sent a request to join this project.')
            return redirect('projects:project_detail', pk=self.project.pk)
        
        return super().dispatch(request, *args, **kwargs)
    
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['project'] = self.project
        kwargs['freelancer'] = self.freelancer_profile
        return kwargs
    
    def form_valid(self, form):
        # Create activity record
        Activity.objects.create(
            project=self.project,
            actor=self.request.user,
            action_type='REQUEST_SENT',
            description=f'{self.request.user.get_full_name()} requested to join the project.'
        )
        
        messages.success(self.request, 'Request sent successfully!')
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['project'] = self.project
        return context
    
    def get_success_url(self):
        return reverse('projects:project_detail', kwargs={'pk': self.project.pk})


class FreelancerRequestListView(LoginRequiredMixin, ListView):
    """View for listing freelancer requests."""
    model = FreelancerRequest
    template_name = 'projects/freelancer_requests_list.html'
    context_object_name = 'requests'
    
    def get_queryset(self):
        user = self.request.user
        project_id = self.kwargs.get('project_id')
        
        # If a project_id is provided, filter requests for that project
        if project_id:
            project = get_object_or_404(Project, pk=project_id)
            # Check if the user is the client owner of the project
            try:
                client_profile = ClientProfile.objects.get(user=user)
                if project.client == client_profile:
                    return FreelancerRequest.objects.filter(project=project)
            except ClientProfile.DoesNotExist:
                pass
            return FreelancerRequest.objects.none()
        
        # Otherwise, show all requests relevant to the user
        # Check if the user has a client profile
        client_profile = ClientProfile.objects.filter(user=user).first()
        if client_profile:
            project_ids = Project.objects.filter(client=client_profile).values_list('id', flat=True)
            return FreelancerRequest.objects.filter(project_id__in=project_ids).select_related('project', 'freelancer__user')
        freelancer_profile = FreelancerProfile.objects.filter(user=user).first()
        if freelancer_profile:
            return FreelancerRequest.objects.filter(freelancer=freelancer_profile).select_related('project')
        return FreelancerRequest.objects.none()
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        
        # Check if the user is a client or freelancer
        context['is_client'] = hasattr(user, 'client')
        context['is_freelancer'] = hasattr(user, 'freelancer')
        
        # If a project_id is provided, add the project to the context
        project_id = self.kwargs.get('project_id')
        if project_id:
            context['project'] = get_object_or_404(Project, pk=project_id)
        
        return context


@role_required('client')
@login_required
def accept_request(request, pk):
    """View for accepting a freelancer request."""
    freelancer_request = get_object_or_404(FreelancerRequest, pk=pk)
    
    # Check if the user is the client owner of the project
    try:
        client_profile = request.user.client
    except ClientProfile.DoesNotExist:
        client_profile = None
    if not client_profile or freelancer_request.project.client_id != client_profile.id:
        messages.error(request, 'You do not have permission to accept this request.')
        return redirect('projects:request_list')
    
    # Check if the request is still pending
    if freelancer_request.status != 'PENDING':
        messages.error(request, 'This request is no longer pending.')
        return redirect('projects:request_list')
    
    # Update request status
    freelancer_request.status = 'APPROVED'
    freelancer_request.save()
    
    # Create a new role for the freelancer in the project
    Role.objects.create(
        project=freelancer_request.project,
        freelancer=freelancer_request.freelancer,
        name='DEVELOPER'  # Default role, can be changed later
    )
    
    # Create activity record
    Activity.objects.create(
        project=freelancer_request.project,
        actor=request.user,
        action_type='REQUEST_APPROVED',
        description=f'Request from {freelancer_request.freelancer.user.get_full_name()} to join the project was approved.'
    )
    
    messages.success(request, 'Request accepted successfully!')
    return redirect('projects:project_detail', pk=freelancer_request.project.pk)


@role_required('client')
@login_required
def decline_request(request, pk):
    """View for declining a freelancer request."""
    freelancer_request = get_object_or_404(FreelancerRequest, pk=pk)
    
    # Check if the user is the client owner of the project
    try:
        client_profile = request.user.client
    except ClientProfile.DoesNotExist:
        client_profile = None
    if not client_profile or freelancer_request.project.client_id != client_profile.id:
        messages.error(request, 'You do not have permission to decline this request.')
        return redirect('projects:request_list')
    
    # Check if the request is still pending
    if freelancer_request.status != 'PENDING':
        messages.error(request, 'This request is no longer pending.')
        return redirect('projects:request_list')
    
    # Update request status
    freelancer_request.status = 'REJECTED'
    freelancer_request.save()
    
    # Create activity record
    Activity.objects.create(
        project=freelancer_request.project,
        actor=request.user,
        action_type='REQUEST_REJECTED',
        description=f'Request from {freelancer_request.freelancer.user.get_full_name()} to join the project was rejected.'
    )
    
    messages.success(request, 'Request declined successfully!')
    return redirect('projects:request_list')


@role_required('client')
@login_required
def cancel_request(request, pk):
    """View for canceling a freelancer request."""
    freelancer_request = get_object_or_404(FreelancerRequest, pk=pk)
    
    # Check if the user is the freelancer who sent the request
    try:
        freelancer_profile = request.user.freelancer
    except FreelancerProfile.DoesNotExist:
        freelancer_profile = None
    if not freelancer_profile or freelancer_request.freelancer_id != freelancer_profile.id:
        messages.error(request, 'You do not have permission to cancel this request.')
        return redirect('projects:request_list')
    
    # Check if the request is still pending
    if freelancer_request.status != 'PENDING':
        messages.error(request, 'This request is no longer pending and cannot be canceled.')
        return redirect('projects:request_list')
    
    # Delete the request
    project = freelancer_request.project
    freelancer_request.delete()
    
    messages.success(request, 'Request canceled successfully!')
    return redirect('projects:request_list')