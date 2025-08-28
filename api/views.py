from rest_framework import viewsets, permissions, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response


from projects.models import (
    Project, Invitation, FreelancerRequest,
    Role, Milestone, Activity
)
from accounts.models import FreelancerProfile, ClientProfile
from notifications.utils import emit_notification
from .serializers import (
    ProjectListSerializer, ProjectDetailSerializer,
    InvitationSerializer, FreelancerRequestSerializer,
    RoleSerializer, MilestoneSerializer, ActivitySerializer,
    PublicFreelancerSerializer, PublicClientSerializer, PublicProjectListSerializer,
)
from .permissions import (
    IsClientOwner, IsProjectParticipant,
    IsInvitationRecipient, IsRequestSender, IsClientUser, IsFreelancerUser,
    ReadOnly
)


class ProjectViewSet(viewsets.ModelViewSet):
    """ViewSet for managing projects."""
    queryset = Project.objects.all()
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['title', 'description']
    ordering_fields = ['created_at', 'updated_at', 'title']
    ordering = ['-created_at']
    
    def get_serializer_class(self):
        if self.action == 'list':
            return ProjectListSerializer
        return ProjectDetailSerializer
    
    def get_permissions(self):
        if self.action in ['create']:
            permission_classes = [IsClientUser]
        elif self.action in ['update', 'partial_update', 'destroy']:
            permission_classes = [IsClientOwner]
        elif self.action in ['retrieve']:
            permission_classes = [IsProjectParticipant | ReadOnly]
        else:
            permission_classes = [permissions.IsAuthenticated]
        return [permission() for permission in permission_classes]
    
    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        qs = Project.objects.none()

        # Scope by role
        try:
            client_profile = ClientProfile.objects.get(user=user)
            qs = Project.objects.select_related('client', 'client__user').filter(client=client_profile)
        except ClientProfile.DoesNotExist:
            try:
                freelancer_profile = FreelancerProfile.objects.get(user=user)
                project_ids = (
                    Role.objects
                    .filter(freelancer=freelancer_profile)
                    .values_list('project_id', flat=True)
                )
                qs = (
                    Project.objects
                    .select_related('client', 'client__user')
                    .filter(id__in=project_ids)
                )
            except FreelancerProfile.DoesNotExist:
                qs = Project.objects.none()

        # Filters
        status_param = params.get('status')
        if status_param:
            qs = qs.filter(status=status_param.upper())

        # active=true -> current active work
        if params.get('active') in ['1', 'true', 'True', 'yes']:
            qs = qs.filter(status='ACTIVE')

        # archived=true -> past projects
        if params.get('archived') in ['1', 'true', 'True', 'yes']:
            qs = qs.filter(status__in=['COMPLETED', 'ARCHIVED'])

        return qs
    
    @action(detail=True, methods=['get'])
    def activities(self, request, pk=None):
        """Get all activities for a project."""
        project = self.get_object()
        activities = Activity.objects.filter(project=project).order_by('-created_at')
        page = self.paginate_queryset(activities)
        if page is not None:
            serializer = ActivitySerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = ActivitySerializer(activities, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def milestones(self, request, pk=None):
        """Get all milestones for a project."""
        project = self.get_object()
        milestones = Milestone.objects.filter(project=project).order_by('due_date')
        serializer = MilestoneSerializer(milestones, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def roles(self, request, pk=None):
        """Get all roles for a project."""
        project = self.get_object()
        roles = Role.objects.filter(project=project)
        serializer = RoleSerializer(roles, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def invitations(self, request, pk=None):
        """Get all invitations for a project."""
        project = self.get_object()
        invitations = Invitation.objects.filter(project=project)
        serializer = InvitationSerializer(invitations, many=True, context={'request': request})
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def requests(self, request, pk=None):
        """Get all freelancer requests for a project."""
        project = self.get_object()
        requests = FreelancerRequest.objects.filter(project=project)
        serializer = FreelancerRequestSerializer(requests, many=True, context={'request': request})
        return Response(serializer.data)


class InvitationViewSet(viewsets.ModelViewSet):
    """ViewSet for managing invitations."""
    queryset = Invitation.objects.all()
    serializer_class = InvitationSerializer
    filter_backends = [filters.OrderingFilter]
    ordering_fields = ['created_at', 'expires_at']
    ordering = ['-created_at']
    
    def get_permissions(self):
        if self.action in ['create', 'destroy']:
            permission_classes = [IsClientOwner]
        elif self.action in ['update', 'partial_update']:
            permission_classes = [IsClientOwner | IsInvitationRecipient]
        else:
            permission_classes = [IsClientOwner | IsInvitationRecipient]
        return [permission() for permission in permission_classes]
    
    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        qs = Invitation.objects.none()

        try:
            client_profile = ClientProfile.objects.get(user=user)
            qs = Invitation.objects.select_related('project', 'client__user', 'freelancer__user').filter(client=client_profile)
        except ClientProfile.DoesNotExist:
            try:
                freelancer_profile = FreelancerProfile.objects.get(user=user)
                qs = Invitation.objects.select_related('project', 'client__user', 'freelancer__user').filter(freelancer=freelancer_profile)
            except FreelancerProfile.DoesNotExist:
                qs = Invitation.objects.none()

        status_param = params.get('status')
        if status_param:
            qs = qs.filter(status=status_param.upper())

        return qs
    
    def perform_create(self, serializer):
        serializer.save()
        
        # Notify freelancer of new invitation
        invitation = serializer.instance
        try:
            emit_notification(
                recipient=invitation.freelancer.user,
                sender=invitation.client.user,
                project=invitation.project,
                notification_type='INVITATION_SENT',
                message=f"You have been invited to join the project {invitation.project.title}",
                payload={
                    'kind': 'invitation',
                    'status': invitation.status,
                    'project_title': invitation.project.title,
                }
            )
        except Exception:
            # Best-effort, do not block API on WS issues
            pass
        
        # TODO: Send email notification to freelancer
        # from django.core.mail import send_mail
        # send_mail(
        #     'Invitation to join a project',
        #     f'You have been invited to join the project {serializer.instance.project.title}',
        #     'from@example.com',
        #     [serializer.instance.freelancer.user.email],
        #     fail_silently=False,
        # )
    
    @action(detail=False, methods=['get'])
    def pending(self, request):
        """Get all pending invitations for the current user."""
        queryset = self.get_queryset().filter(status='PENDING')
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def accept(self, request, pk=None):
        """Accept an invitation."""
        invitation = self.get_object()
        
        # Check if the invitation is pending and not expired
        if invitation.status != 'PENDING':
            return Response(
                {"detail": "This invitation has already been processed."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if invitation.is_expired():
            invitation.status = 'EXPIRED'
            invitation.save()
            return Response(
                {"detail": "This invitation has expired."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Update invitation status
        invitation.status = 'ACCEPTED'
        invitation.save()
        
        # Create a default role for the freelancer in the project
        Role.objects.create(
            project=invitation.project,
            freelancer=invitation.freelancer,
            name='DEVELOPER'  # Default role
        )
        
        # Create activity for invitation accepted
        Activity.objects.create(
            project=invitation.project,
            actor=request.user,
            action_type='INVITATION_ACCEPTED',
            description=f"{request.user.username} accepted invitation to join the project"
        )
        # Notify client that invitation was accepted
        try:
            emit_notification(
                recipient=invitation.client.user,
                sender=request.user,
                project=invitation.project,
                notification_type='INVITATION_ACCEPTED',
                message=f"{request.user.username} accepted the invitation for {invitation.project.title}",
                payload={
                    'kind': 'invitation',
                    'status': 'ACCEPTED',
                    'project_title': invitation.project.title,
                }
            )
        except Exception:
            pass
        
        return Response({"detail": "Invitation accepted successfully."}, status=status.HTTP_200_OK)
    
    @action(detail=True, methods=['post'])
    def decline(self, request, pk=None):
        """Decline an invitation."""
        invitation = self.get_object()
        
        # Check if the invitation is pending and not expired
        if invitation.status != 'PENDING':
            return Response(
                {"detail": "This invitation has already been processed."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if invitation.is_expired():
            invitation.status = 'EXPIRED'
            invitation.save()
            return Response(
                {"detail": "This invitation has expired."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Update invitation status
        invitation.status = 'DECLINED'
        invitation.save()
        
        # Create activity for invitation declined
        Activity.objects.create(
            project=invitation.project,
            actor=request.user,
            action_type='INVITATION_DECLINED',
            description=f"{request.user.username} declined invitation to join the project"
        )
        # Notify client that invitation was declined
        try:
            emit_notification(
                recipient=invitation.client.user,
                sender=request.user,
                project=invitation.project,
                notification_type='INVITATION_DECLINED',
                message=f"{request.user.username} declined the invitation for {invitation.project.title}",
                payload={
                    'kind': 'invitation',
                    'status': 'DECLINED',
                    'project_title': invitation.project.title,
                }
            )
        except Exception:
            pass
        
        return Response({"detail": "Invitation declined successfully."}, status=status.HTTP_200_OK)


class FreelancerRequestViewSet(viewsets.ModelViewSet):
    """ViewSet for managing freelancer requests."""
    queryset = FreelancerRequest.objects.all()
    serializer_class = FreelancerRequestSerializer
    filter_backends = [filters.OrderingFilter]
    ordering_fields = ['created_at', 'expires_at']
    ordering = ['-created_at']
    
    def get_permissions(self):
        if self.action in ['create']:
            permission_classes = [IsFreelancerUser]
        elif self.action in ['update', 'partial_update', 'destroy']:
            permission_classes = [IsRequestSender]
        elif self.action in ['approve', 'reject']:
            permission_classes = [IsClientOwner]
        else:
            permission_classes = [IsClientOwner | IsRequestSender]
        return [permission() for permission in permission_classes]
    
    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        qs = FreelancerRequest.objects.none()

        try:
            client_profile = ClientProfile.objects.get(user=user)
            project_ids = Project.objects.filter(client=client_profile).values_list('id', flat=True)
            qs = FreelancerRequest.objects.select_related('project__client__user', 'freelancer__user').filter(project_id__in=project_ids)
        except ClientProfile.DoesNotExist:
            try:
                freelancer_profile = FreelancerProfile.objects.get(user=user)
                qs = FreelancerRequest.objects.select_related('project__client__user', 'freelancer__user').filter(freelancer=freelancer_profile)
            except FreelancerProfile.DoesNotExist:
                qs = FreelancerRequest.objects.none()

        status_param = params.get('status')
        if status_param:
            qs = qs.filter(status=status_param.upper())

        return qs
    
    @action(detail=False, methods=['get'])
    def pending(self, request):
        """Get all pending requests for the current user."""
        queryset = self.get_queryset().filter(status='PENDING')
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """Approve a freelancer request."""
        freelancer_request = self.get_object()
        
        # Check if the request is pending and not expired
        if freelancer_request.status != 'PENDING':
            return Response(
                {"detail": "This request has already been processed."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if freelancer_request.is_expired():
            freelancer_request.status = 'EXPIRED'
            freelancer_request.save()
            return Response(
                {"detail": "This request has expired."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Update request status
        freelancer_request.status = 'APPROVED'
        freelancer_request.save()
        
        # Create a default role for the freelancer in the project
        Role.objects.create(
            project=freelancer_request.project,
            freelancer=freelancer_request.freelancer,
            name='DEVELOPER'  # Default role
        )
        
        # Create activity for request approved
        Activity.objects.create(
            project=freelancer_request.project,
            actor=request.user,
            action_type='REQUEST_APPROVED',
            description=f"Request from {freelancer_request.freelancer.user.username} was approved"
        )
        # Notify freelancer of approval
        try:
            emit_notification(
                recipient=freelancer_request.freelancer.user,
                sender=request.user,
                project=freelancer_request.project,
                notification_type='REQUEST_APPROVED',
                message=f"Your request to join {freelancer_request.project.title} was approved",
                payload={
                    'kind': 'request',
                    'status': 'APPROVED',
                    'project_title': freelancer_request.project.title,
                }
            )
        except Exception:
            pass
        
        return Response({"detail": "Request approved successfully."}, status=status.HTTP_200_OK)
    
    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        """Reject a freelancer request."""
        freelancer_request = self.get_object()
        
        # Check if the request is pending and not expired
        if freelancer_request.status != 'PENDING':
            return Response(
                {"detail": "This request has already been processed."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if freelancer_request.is_expired():
            freelancer_request.status = 'EXPIRED'
            freelancer_request.save()
            return Response(
                {"detail": "This request has expired."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Update request status
        freelancer_request.status = 'REJECTED'
        freelancer_request.save()
        
        # Create activity for request rejected
        Activity.objects.create(
            project=freelancer_request.project,
            actor=request.user,
            action_type='REQUEST_REJECTED',
            description=f"Request from {freelancer_request.freelancer.user.username} was rejected"
        )
        # Notify freelancer of rejection
        try:
            emit_notification(
                recipient=freelancer_request.freelancer.user,
                sender=request.user,
                project=freelancer_request.project,
                notification_type='REQUEST_REJECTED',
                message=f"Your request to join {freelancer_request.project.title} was rejected",
                payload={
                    'kind': 'request',
                    'status': 'REJECTED',
                    'project_title': freelancer_request.project.title,
                }
            )
        except Exception:
            pass
        
        return Response({"detail": "Request rejected successfully."}, status=status.HTTP_200_OK)


class RoleViewSet(viewsets.ModelViewSet):
    """ViewSet for managing roles."""
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    
    def get_permissions(self):
        permission_classes = [IsClientOwner]
        return [permission() for permission in permission_classes]
    
    def get_queryset(self):
        user = self.request.user
        
        # Check if the user has a client profile
        try:
            client_profile = ClientProfile.objects.get(user=user)
            # Return all roles for projects owned by the client
            project_ids = Project.objects.filter(client=client_profile).values_list('id', flat=True)
            return Role.objects.filter(project_id__in=project_ids)
        except ClientProfile.DoesNotExist:
            pass
        
        # Check if the user has a freelancer profile
        try:
            freelancer_profile = FreelancerProfile.objects.get(user=user)
            # Return all roles assigned to the freelancer
            return Role.objects.filter(freelancer=freelancer_profile)
        except FreelancerProfile.DoesNotExist:
            pass
        
        # If the user is neither a client nor a freelancer, return an empty queryset
        return Role.objects.none()
    
    def perform_create(self, serializer):
        role = serializer.save()
        
        # Create activity for role assigned
        Activity.objects.create(
            project=role.project,
            actor=self.request.user,
            action_type='ROLE_ASSIGNED',
            description=f"{role.get_name_display()} role assigned to {role.freelancer.user.username}"
        )
    
    def perform_destroy(self, instance):
        # Create activity for role removed
        Activity.objects.create(
            project=instance.project,
            actor=self.request.user,
            action_type='ROLE_REMOVED',
            description=f"{instance.get_name_display()} role removed from {instance.freelancer.user.username}"
        )
        
        instance.delete()


class MilestoneViewSet(viewsets.ModelViewSet):
    """ViewSet for managing milestones."""
    queryset = Milestone.objects.all()
    serializer_class = MilestoneSerializer
    filter_backends = [filters.OrderingFilter]
    ordering_fields = ['due_date', 'created_at']
    ordering = ['due_date']
    
    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            permission_classes = [IsClientOwner]
        else:
            permission_classes = [IsProjectParticipant]
        return [permission() for permission in permission_classes]
    
    def get_queryset(self):
        user = self.request.user
        
        # Check if the user has a client profile
        try:
            client_profile = ClientProfile.objects.get(user=user)
            # Return all milestones for projects owned by the client
            project_ids = Project.objects.filter(client=client_profile).values_list('id', flat=True)
            return Milestone.objects.filter(project_id__in=project_ids)
        except ClientProfile.DoesNotExist:
            pass
        
        # Check if the user has a freelancer profile
        try:
            freelancer_profile = FreelancerProfile.objects.get(user=user)
            # Return all milestones for projects where the freelancer has a role
            project_ids = Role.objects.filter(freelancer=freelancer_profile).values_list('project_id', flat=True)
            return Milestone.objects.filter(project_id__in=project_ids)
        except FreelancerProfile.DoesNotExist:
            pass
        
        # If the user is neither a client nor a freelancer, return an empty queryset
        return Milestone.objects.none()
    
    def perform_create(self, serializer):
        milestone = serializer.save()
        
        # Create activity for milestone created
        Activity.objects.create(
            project=milestone.project,
            actor=self.request.user,
            action_type='MILESTONE_CREATED',
            description=f"Milestone '{milestone.title}' created"
        )
    
    def perform_update(self, serializer):
        old_status = serializer.instance.status
        milestone = serializer.save()
        
        # Create activity for milestone updated
        Activity.objects.create(
            project=milestone.project,
            actor=self.request.user,
            action_type='MILESTONE_UPDATED',
            description=f"Milestone '{milestone.title}' updated"
        )
        
        # Create activity for milestone completed if status changed to COMPLETED
        if old_status != 'COMPLETED' and milestone.status == 'COMPLETED':
            Activity.objects.create(
                project=milestone.project,
                actor=self.request.user,
                action_type='MILESTONE_COMPLETED',
                description=f"Milestone '{milestone.title}' completed"
            )


class ActivityViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for viewing activities."""
    queryset = Activity.objects.all()
    serializer_class = ActivitySerializer
    filter_backends = [filters.OrderingFilter]
    ordering_fields = ['created_at']
    ordering = ['-created_at']
    
    def get_permissions(self):
        permission_classes = [IsProjectParticipant]
        return [permission() for permission in permission_classes]
    
    def get_queryset(self):
        user = self.request.user
        
        # Check if the user has a client profile
        try:
            client_profile = ClientProfile.objects.get(user=user)
            # Return all activities for projects owned by the client
            project_ids = Project.objects.filter(client=client_profile).values_list('id', flat=True)
            return Activity.objects.filter(project_id__in=project_ids)
        except ClientProfile.DoesNotExist:
            pass
        
        # Check if the user has a freelancer profile
        try:
            freelancer_profile = FreelancerProfile.objects.get(user=user)
            # Return all activities for projects where the freelancer has a role
            project_ids = Role.objects.filter(freelancer=freelancer_profile).values_list('project_id', flat=True)
            return Activity.objects.filter(project_id__in=project_ids)
        except FreelancerProfile.DoesNotExist:
            pass
        
        # If the user is neither a client nor a freelancer, return an empty queryset
        return Activity.objects.none()


# Public read-only endpoints for home listings
class PublicFreelancerViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = FreelancerProfile.objects.select_related('user').all()
    serializer_class = PublicFreelancerSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['user__first_name', 'user__last_name', 'skills', 'bio', 'business_name']
    ordering_fields = ['created_at', 'hourly_rate', 'user__first_name']
    ordering = ['-created_at']


class PublicClientViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ClientProfile.objects.select_related('user').all()
    serializer_class = PublicClientSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['company_name', 'industry', 'user__first_name', 'user__last_name']
    ordering_fields = ['company_name']
    ordering = ['company_name']


class PublicProjectViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Project.objects.select_related('client', 'client__user').all()
    serializer_class = PublicProjectListSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['title', 'description', 'client__company_name']
    ordering_fields = ['created_at', 'title']
    ordering = ['-created_at']
