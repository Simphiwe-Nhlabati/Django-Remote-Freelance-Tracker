from rest_framework import serializers
from django.contrib.auth import get_user_model
from projects.models import (
    Project, Invitation, FreelancerRequest, 
    Role, Milestone, Activity
)
from accounts.models import FreelancerProfile, ClientProfile

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']
        read_only_fields = ['id']


class ClientProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    
    class Meta:
        model = ClientProfile
        fields = ['id', 'user', 'company_name', 'company_website', 'company_description']
        read_only_fields = ['id']


class FreelancerProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    
    class Meta:
        model = FreelancerProfile
        fields = ['id', 'user', 'skills', 'bio', 'hourly_rate']
        read_only_fields = ['id']


class RoleSerializer(serializers.ModelSerializer):
    freelancer = FreelancerProfileSerializer(read_only=True)
    freelancer_id = serializers.UUIDField(write_only=True, required=False)
    project_id = serializers.UUIDField(write_only=True, required=False)
    
    class Meta:
        model = Role
        fields = ['id', 'project', 'project_id', 'freelancer', 'freelancer_id', 
                  'name', 'custom_name', 'assigned_at', 'updated_at']
        read_only_fields = ['id', 'project', 'freelancer', 'assigned_at', 'updated_at']
    
    def create(self, validated_data):
        freelancer_id = validated_data.pop('freelancer_id', None)
        project_id = validated_data.pop('project_id', None)
        
        if freelancer_id and project_id:
            validated_data['freelancer'] = FreelancerProfile.objects.get(id=freelancer_id)
            validated_data['project'] = Project.objects.get(id=project_id)
        
        return super().create(validated_data)


class MilestoneSerializer(serializers.ModelSerializer):
    project_id = serializers.UUIDField(write_only=True, required=False)
    is_overdue = serializers.BooleanField(read_only=True, source='is_overdue')
    
    class Meta:
        model = Milestone
        fields = ['id', 'project', 'project_id', 'title', 'description', 
                  'due_date', 'status', 'is_overdue', 'created_at', 'updated_at']
        read_only_fields = ['id', 'project', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        project_id = validated_data.pop('project_id', None)
        
        if project_id:
            validated_data['project'] = Project.objects.get(id=project_id)
        
        return super().create(validated_data)


class ActivitySerializer(serializers.ModelSerializer):
    actor = UserSerializer(read_only=True)
    
    class Meta:
        model = Activity
        fields = ['id', 'project', 'actor', 'action_type', 'description', 'created_at']
        read_only_fields = ['id', 'project', 'actor', 'created_at']


class ProjectListSerializer(serializers.ModelSerializer):
    client = ClientProfileSerializer(read_only=True)
    milestones_count = serializers.SerializerMethodField()
    freelancers_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Project
        fields = ['id', 'title', 'description', 'client', 'status', 
                  'milestones_count', 'freelancers_count', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_milestones_count(self, obj):
        return obj.milestones.count()
    
    def get_freelancers_count(self, obj):
        return obj.roles.values('freelancer').distinct().count()


class ProjectDetailSerializer(serializers.ModelSerializer):
    client = ClientProfileSerializer(read_only=True)
    client_id = serializers.UUIDField(write_only=True, required=False)
    milestones = MilestoneSerializer(many=True, read_only=True)
    roles = serializers.SerializerMethodField()
    activities = ActivitySerializer(many=True, read_only=True)
    
    class Meta:
        model = Project
        fields = ['id', 'title', 'description', 'client', 'client_id', 'status', 
                  'hourly_rate', 'milestones', 'roles', 'activities', 
                  'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_roles(self, obj):
        # Group roles by freelancer
        roles_by_freelancer = {}
        for role in obj.roles.all():
            if role.freelancer_id not in roles_by_freelancer:
                roles_by_freelancer[role.freelancer_id] = {
                    'freelancer': FreelancerProfileSerializer(role.freelancer).data,
                    'roles': []
                }
            
            role_data = {
                'id': role.id,
                'name': role.get_name_display() if role.name != 'CUSTOM' else role.custom_name,
                'assigned_at': role.assigned_at
            }
            roles_by_freelancer[role.freelancer_id]['roles'].append(role_data)
        
        return list(roles_by_freelancer.values())
    
    def create(self, validated_data):
        client_id = validated_data.pop('client_id', None)
        
        if client_id:
            validated_data['client'] = ClientProfile.objects.get(id=client_id)
        else:
            # Get client from the request user
            user = self.context['request'].user
            validated_data['client'] = ClientProfile.objects.get(user=user)
        
        project = super().create(validated_data)
        
        # Create activity for project creation
        Activity.objects.create(
            project=project,
            actor=self.context['request'].user,
            action_type='PROJECT_CREATED',
            description=f"Project '{project.title}' was created"
        )
        
        return project
    
    def update(self, instance, validated_data):
        old_status = instance.status
        project = super().update(instance, validated_data)
        
        # Create activity for project update
        Activity.objects.create(
            project=project,
            actor=self.context['request'].user,
            action_type='PROJECT_UPDATED',
            description=f"Project '{project.title}' was updated"
        )
        
        # Create activity for status change if status was updated
        if 'status' in validated_data and old_status != project.status:
            Activity.objects.create(
                project=project,
                actor=self.context['request'].user,
                action_type='PROJECT_STATUS_CHANGED',
                description=f"Project status changed from '{old_status}' to '{project.status}'"
            )
        
        return project


class InvitationSerializer(serializers.ModelSerializer):
    project = ProjectListSerializer(read_only=True)
    project_id = serializers.UUIDField(write_only=True)
    client = ClientProfileSerializer(read_only=True)
    freelancer = FreelancerProfileSerializer(read_only=True)
    freelancer_id = serializers.UUIDField(write_only=True)
    is_expired = serializers.BooleanField(read_only=True, source='is_expired')
    
    class Meta:
        model = Invitation
        fields = ['id', 'project', 'project_id', 'client', 'freelancer', 'freelancer_id',
                  'token', 'status', 'message', 'expires_at', 'is_expired', 
                  'created_at', 'updated_at']
        read_only_fields = ['id', 'client', 'token', 'expires_at', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        project_id = validated_data.pop('project_id')
        freelancer_id = validated_data.pop('freelancer_id')
        
        # Get project and validate client ownership
        project = Project.objects.get(id=project_id)
        user = self.context['request'].user
        
        if project.client.user != user:
            raise serializers.ValidationError("You can only send invitations for your own projects")
        
        # Set client from project
        validated_data['client'] = project.client
        validated_data['project'] = project
        
        # Get freelancer
        validated_data['freelancer'] = FreelancerProfile.objects.get(id=freelancer_id)
        
        # Generate unique token
        import uuid
        validated_data['token'] = str(uuid.uuid4())
        
        invitation = super().create(validated_data)
        
        # Create activity for invitation sent
        Activity.objects.create(
            project=project,
            actor=user,
            action_type='INVITATION_SENT',
            description=f"Invitation sent to {invitation.freelancer.user.username}"
        )
        
        return invitation
    
    def update(self, instance, validated_data):
        old_status = instance.status
        invitation = super().update(instance, validated_data)
        
        # Create activity for status change if status was updated
        if 'status' in validated_data and old_status != invitation.status:
            action_type = None
            if invitation.status == 'ACCEPTED':
                action_type = 'INVITATION_ACCEPTED'
            elif invitation.status == 'DECLINED':
                action_type = 'INVITATION_DECLINED'
            
            if action_type:
                Activity.objects.create(
                    project=invitation.project,
                    actor=self.context['request'].user,
                    action_type=action_type,
                    description=f"Invitation {invitation.status.lower()} by {invitation.freelancer.user.username}"
                )
        
        return invitation


class FreelancerRequestSerializer(serializers.ModelSerializer):
    project = ProjectListSerializer(read_only=True)
    project_id = serializers.UUIDField(write_only=True)
    freelancer = FreelancerProfileSerializer(read_only=True)
    is_expired = serializers.BooleanField(read_only=True, source='is_expired')
    
    class Meta:
        model = FreelancerRequest
        fields = ['id', 'project', 'project_id', 'freelancer', 'message', 
                  'status', 'expires_at', 'is_expired', 'created_at', 'updated_at']
        read_only_fields = ['id', 'freelancer', 'expires_at', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        project_id = validated_data.pop('project_id')
        
        # Get project
        project = Project.objects.get(id=project_id)
        validated_data['project'] = project
        
        # Set freelancer from request user
        user = self.context['request'].user
        validated_data['freelancer'] = FreelancerProfile.objects.get(user=user)
        
        # Check if request already exists
        if FreelancerRequest.objects.filter(
            project=project, 
            freelancer=validated_data['freelancer']
        ).exists():
            raise serializers.ValidationError("You have already sent a request to join this project")
        
        request = super().create(validated_data)
        
        # Create activity for request sent
        Activity.objects.create(
            project=project,
            actor=user,
            action_type='REQUEST_SENT',
            description=f"{user.username} requested to join the project"
        )
        
        return request


# Public/lightweight serializers for home listings
class UserPublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'first_name', 'last_name']
        read_only_fields = ['id']


class PublicClientSerializer(serializers.ModelSerializer):
    user = UserPublicSerializer(read_only=True)

    class Meta:
        model = ClientProfile
        fields = ['id', 'user', 'company_name', 'industry', 'website']
        read_only_fields = ['id']


class PublicFreelancerSerializer(serializers.ModelSerializer):
    user = UserPublicSerializer(read_only=True)

    class Meta:
        model = FreelancerProfile
        fields = [
            'id', 'user', 'bio', 'skills', 'hourly_rate', 'city', 'country', 'created_at'
        ]
        read_only_fields = ['id']


class PublicProjectListSerializer(serializers.ModelSerializer):
    client = PublicClientSerializer(read_only=True)

    class Meta:
        model = Project
        fields = ['id', 'title', 'description', 'client', 'status', 'created_at']
        read_only_fields = ['id', 'created_at']
