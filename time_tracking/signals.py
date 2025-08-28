from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import UserProfile


# django-simple-history auto-connects for models with HistoricalRecords()
# Example custom signal for consent_screenshots changes
@receiver(post_save, sender=UserProfile)
def record_consent_change(sender, instance, created, **kwargs):
    if not created and 'consent_screenshots' in instance.__dict__:
        # Optionally log or notify on consent change
        pass
