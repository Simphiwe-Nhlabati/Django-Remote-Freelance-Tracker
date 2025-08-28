from rest_framework import serializers
from .models import Requirement, RequirementSubmission
from projects.models import Project
from accounts.models import FreelancerProfile


class RequirementSerializer(serializers.ModelSerializer):
    project_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = Requirement
        fields = [
            'id', 'project', 'project_id', 'key', 'label', 'type', 'constraints',
            'required', 'order', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'project', 'created_at', 'updated_at']

    def create(self, validated_data):
        project_id = validated_data.pop('project_id')
        validated_data['project'] = Project.objects.get(id=project_id)
        return super().create(validated_data)


class RequirementSubmissionSerializer(serializers.ModelSerializer):
    requirement_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = RequirementSubmission
        fields = [
            'id', 'requirement', 'requirement_id', 'user', 'freelancer', 'value',
            'file', 'status', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'requirement', 'user', 'freelancer', 'status', 'created_at', 'updated_at']

    def create(self, validated_data):
        requirement_id = validated_data.pop('requirement_id')
        requirement = Requirement.objects.get(id=requirement_id)
        user = self.context['request'].user
        freelancer = FreelancerProfile.objects.get(user=user)

        # Basic constraints validation (extend as needed)
        if requirement.required and not validated_data.get('value') and not validated_data.get('file'):
            raise serializers.ValidationError('Value or file is required for this requirement.')

        return RequirementSubmission.objects.create(
            requirement=requirement,
            user=user,
            freelancer=freelancer,
            **validated_data
        )
