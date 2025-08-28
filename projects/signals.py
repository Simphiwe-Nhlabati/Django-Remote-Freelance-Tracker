from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Project, Activity


@receiver(post_save, sender=Project)
def project_created_or_updated(sender, instance, created, **kwargs):
    """Record project lifecycle activities on create/update."""
    Activity.objects.create(
        project=instance,
        actor=instance.client.user,
        action_type='PROJECT_CREATED' if created else 'PROJECT_UPDATED',
        description=f"Project '{instance.title}' was {'created' if created else 'updated'}",
    )


# Centralize only project lifecycle to avoid duplicate Activity creation with views