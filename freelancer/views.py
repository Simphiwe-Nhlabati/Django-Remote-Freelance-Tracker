from django.shortcuts import render, redirect
from django.contrib import messages
from accounts.decorators import freelancer_required
from django.utils import timezone
from projects.models import Project, Invitation
from invoices.models import Payment
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from projects.models import Role, FreelancerRequest
from accounts.models import FreelancerProfile

User = get_user_model()


@freelancer_required

# @role_required('freelancer')
@login_required
def freelancer_dashboard(request):
    """
    Freelancer dashboard showing active invitations, past projects, payments received,
    and all invitations. Uses optimized queries and existing relations.
    """
    user = request.user
    try:
        freelancer = user.freelancer
    except FreelancerProfile.DoesNotExist:
        messages.error(request, 'Please create your freelancer profile first.')
        return redirect('accounts:freelancer_create_profile')

    now = timezone.now()

    # Invitations for this freelancer
    invitations_qs = (
        Invitation.objects
        .select_related('project', 'client__user', 'freelancer__user')
        .filter(freelancer=freelancer)
        .order_by('-created_at')
    )

    active_invitations = invitations_qs.filter(status='PENDING', expires_at__gt=now)[:10]
    all_invitations = invitations_qs[:25]

    # Active projects (where freelancer is assigned and project is ACTIVE)
    active_projects = (
        Project.objects.select_related('client', 'client__user')
        .filter(roles__freelancer=freelancer, status='ACTIVE')
        .distinct()
        .order_by('-created_at')[:10]
    )

    # Past projects where freelancer had a role and project is completed/archived
    project_ids = Role.objects.filter(freelancer=freelancer).values_list('project_id', flat=True)
    past_projects = (
        Project.objects.select_related('client', 'client__user')
        .filter(id__in=project_ids, status__in=['COMPLETED', 'ARCHIVED'])
        .order_by('-updated_at')[:10]
    )

    # Payments received for invoices issued by this freelancer
    payments_received = (
        Payment.objects
        .select_related('invoice', 'invoice__recipient', 'invoice__issuer', 'invoice__project')
        .filter(invoice__issuer=user)
        .order_by('-paid_at')[:10]
    )

    # Outstanding requests sent by this freelancer (pending and not expired)
    outstanding_requests = (
        FreelancerRequest.objects
        .select_related('project__client__user', 'freelancer__user')
        .filter(freelancer=freelancer, status='PENDING', expires_at__gt=now)
        .order_by('-created_at')[:10]
    )

    # Quick stats (mirrors client dashboard style but tailored for freelancer)
    stats = {
        'total_projects': Project.objects.filter(roles__freelancer=freelancer).distinct().count(),
        'active_projects': active_projects.count(),
        'pending_invitations': invitations_qs.filter(status='PENDING', expires_at__gt=now).count(),
        'outstanding_requests': outstanding_requests.count(),
    }

    context = {
        'active_invitations': active_invitations,
        'active_projects': active_projects,
        'past_projects': past_projects,
        'payments_received': payments_received,
        'all_invitations': all_invitations,
        'outstanding_requests': outstanding_requests,
        'stats': stats,
    }

    return render(request, 'dashboards/freelancer_dashboard.html', context)


@freelancer_required
def modify_freelancer_profile(request):
    """
    View function for modifying the freelancer profile.
    This function updates the user's profile information.
    """
    if request.method == 'POST':
        request.user.email = request.POST.get('email')
        request.user.first_name = request.POST.get('first_name')
        request.user.last_name = request.POST.get('last_name')
        request.user.save()
        messages.success(request, 'Profile updated successfully!')
        return redirect('freelancer_dashboard')

    return render(request, 'profiles/profile.html', {'user': request.user})


def view_freelancer_profile(request, user_id):
    """
    View function for viewing the freelancer profile.
    This function displays the user's profile information.
    """
    user = User.objects.get(id=user_id)
    return render(request, 'profiles/freelance_profile.html', {'user': user})