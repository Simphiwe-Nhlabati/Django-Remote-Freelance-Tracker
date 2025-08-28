from django.shortcuts import render
from accounts.models import CustomUser, ClientProfile
from accounts.decorators import client_required
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import redirect
from django.db.models import Q, Count

# Domain models for dashboard data
from projects.models import Project, Invitation, FreelancerRequest
from invoices.models import Invoice, Payment

# Create your views here.
# @role_required('client')
@client_required
@login_required
def client_dashboard(request):
    """
    Client dashboard with active/past projects, invitations sent, requests received,
    issued invoices, recent payments, and quick stats.
    """
    user = request.user
    try:
        client = user.client
    except ClientProfile.DoesNotExist:
        messages.error(request, 'Please create your client profile first.')
        return redirect('accounts:client_create_profile')

    projects_qs = Project.objects.select_related('client', 'client__user').filter(client=client)
    # Show both DRAFT and ACTIVE as current projects on dashboard
    projects_active = projects_qs.filter(status__in=['DRAFT', 'ACTIVE']).order_by('-created_at')[:10]
    projects_past = projects_qs.filter(status__in=['COMPLETED', 'ARCHIVED']).order_by('-updated_at')[:10]

    invitations_sent_qs = (
        Invitation.objects
        .select_related('project', 'client__user', 'freelancer__user')
        .filter(client=client)
        .order_by('-created_at')
    )
    invitations_sent = invitations_sent_qs[:10]

    # Requests for projects owned by client
    project_ids = projects_qs.values_list('id', flat=True)
    requests_received = (
        FreelancerRequest.objects
        .select_related('project__client__user', 'freelancer__user')
        .filter(project_id__in=project_ids)
        .order_by('-created_at')[:10]
    )

    invoices_issued = (
        Invoice.objects
        .select_related('project', 'issuer', 'recipient')
        .filter(issuer=user)
        .order_by('-created_at')[:10]
    )

    recent_payments = (
        Payment.objects
        .select_related('invoice', 'invoice__project')
        .filter(invoice__recipient=user)
        .order_by('-paid_at')[:10]
    )

    unpaid_invoices_count = (
        Invoice.objects.filter(recipient=user).exclude(status__in=['paid', 'canceled']).count()
    )

    stats = {
        'total_projects': projects_qs.count(),
        'active_projects': projects_qs.filter(status='ACTIVE').count(),
        'pending_invitations': invitations_sent_qs.filter(status='PENDING').count(),
        'unpaid_invoices': unpaid_invoices_count,
    }

    return render(request, 'dashboards/client_dashboard.html', {
        'projects_active': projects_active,
        'projects_past': projects_past,
        'invitations_sent': invitations_sent,
        'requests_received': requests_received,
        'invoices_issued': invoices_issued,
        'recent_payments': recent_payments,
        'stats': stats,
    })


@client_required
def modify_client_profile(request):
    if request.method == 'POST':
        request.user.email = request.POST.get('email')
        request.user.first_name = request.POST.get('first_name')
        request.user.last_name = request.POST.get('last_name')
        request.user.save()
        messages.success(request, 'Profile updated successfully')
        return redirect('client_dashboard')
    return render(request, 'profiles/profile.html', {'user': request.user})


def view_client_profile(request, user_id):
    user = User.objects.get(id=user_id)
    return render(request, 'profiles/client_profile.html', {'user': user})
