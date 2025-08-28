from rest_framework import viewsets, permissions
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.authentication import SessionAuthentication
from django.db.models import Q

from .models import Requirement, RequirementSubmission
from .serializers import RequirementSerializer, RequirementSubmissionSerializer


class IsProjectMember(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        user = request.user
        if hasattr(obj, 'project'):
            project = obj.project
        else:
            project = obj.requirement.project
        return (
            user.is_superuser
            or project.client == user
            or project.roles.filter(freelancer__user=user).exists()
        )

    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated


class RequirementViewSet(viewsets.ModelViewSet):
    queryset = Requirement.objects.all().select_related('project')
    serializer_class = RequirementSerializer
    permission_classes = [IsAuthenticated, IsProjectMember]
    authentication_classes = [JWTAuthentication, SessionAuthentication]

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser:
            return self.queryset
        return self.queryset.filter(
            Q(project__client=user) |
            Q(project__roles__freelancer__user=user)
        ).distinct()


class RequirementSubmissionViewSet(viewsets.ModelViewSet):
    queryset = (
        RequirementSubmission.objects.all()
        .select_related('requirement', 'user', 'freelancer')
    )
    serializer_class = RequirementSubmissionSerializer
    permission_classes = [IsAuthenticated, IsProjectMember]
    authentication_classes = [JWTAuthentication, SessionAuthentication]

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser:
            return self.queryset
        return self.queryset.filter(
            Q(user=user) |
            Q(requirement__project__client=user) |
            Q(requirement__project__roles__freelancer__user=user)
        ).distinct()
