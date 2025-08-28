from django.utils import timezone
from typing import Dict

from projects.models import Invitation, FreelancerRequest
from accounts.models import FreelancerProfile


def freelancer_counts(request) -> Dict[str, int]:
    """
    Provide global counts for freelancer-related pending items.
    Exposed keys (0 if not applicable):
    - active_invitations_count
    - outstanding_requests_count
    """
    counts = {
        'active_invitations_count': 0,
        'outstanding_requests_count': 0,
    }

    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated:
        return counts

    # Only for freelancers who have a profile
    if getattr(user, 'role', None) != 'freelancer':
        return counts

    try:
        freelancer = user.freelancer
    except FreelancerProfile.DoesNotExist:
        return counts

    now = timezone.now()

    counts['active_invitations_count'] = Invitation.objects.filter(
        freelancer=freelancer,
        status='PENDING',
        expires_at__gt=now,
    ).count()

    counts['outstanding_requests_count'] = FreelancerRequest.objects.filter(
        freelancer=freelancer,
        status='PENDING',
        expires_at__gt=now,
    ).count()

    return counts
