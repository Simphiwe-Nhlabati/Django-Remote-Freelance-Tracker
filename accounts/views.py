from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import SetPasswordForm, AuthenticationForm
from django.contrib.auth.views import PasswordResetView, PasswordResetConfirmView
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMessage
from django.http import JsonResponse
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.views.generic import UpdateView
from django.db import transaction
from django.core.exceptions import ValidationError
from django_ratelimit.decorators import ratelimit
from django.http import JsonResponse
from datetime import timedelta
import secrets
from hashlib import sha1
from django.db.utils import IntegrityError
from utils.rate_limit_utils import rate_limit, sensitive_endpoint

from .forms import (
    UserRegisterForm, UserLoginForm, UserResetPasswordForm,
    UserUpdateForm, FreelancerProfileUpdateForm, ClientProfileUpdateForm, 
    FreelancerProfileCreateForm, ClientProfileCreateForm
)
from .models import CustomUser, ResetToken, FreelancerProfile, ClientProfile
from .decorators import role_required
from projects.models import Project, Invitation, FreelancerRequest, Role
from invoices.models import Invoice, Payment

User = get_user_model()


# Create your views here.
def rate_limited_view(request):
    return JsonResponse({'message': 'Request successful'})


def custom_ratelimit_response(request, exception):
    return JsonResponse({'error': 'Too many requests, please try again later.'}, status=429)


def home_view(request):
    """
    Render the public home page with server-rendered first page lists for
    freelancers, projects, and clients. Optimized and paginated.
    """
    from django.core.paginator import Paginator

    # Basic filters (can be extended later)
    page_size = 6

    freelancers_qs = (
        FreelancerProfile.objects.select_related('user')
        .order_by('-created_at')
    )
    projects_qs = (
        Project.objects.select_related('client', 'client__user')
        .order_by('-created_at')
    )
    clients_qs = (
        ClientProfile.objects.select_related('user')
        .order_by('user__first_name', 'user__last_name')
    )

    freelancers = Paginator(freelancers_qs, page_size).get_page(1)
    projects = Paginator(projects_qs, page_size).get_page(1)
    clients = Paginator(clients_qs, page_size).get_page(1)

    context = {
        'freelancers': freelancers,
        'projects': projects,
        'clients': clients,
    }
    return render(request, 'accounts/home.html', context)


@sensitive_endpoint(rate='5/m')
@transaction.atomic
def register_user(request):
    """
    User registration view with rate limiting for sensitive operations.
    """
    if request.method == "POST":
        form = UserRegisterForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save()
            login(request, user)
            
        # username = form.cleaned_data.get('username')
        # email = form.cleaned_data.get('email')
        # password = form.cleaned_data.get('password1')
        # first_name = form.cleaned_data.get('first_name')
        # last_name = form.cleaned_data.get('last_name')
            role = form.cleaned_data.get('role')

        # if not username:
        #     form.add_error('username', 'Username is required.')
        #     return render(request, 'accounts/register_user.html', {'form': form})

        # try:
        #     with transaction.atomic():
        #         user = User.objects.create_user(
        #             username=username,
        #             email=email,
        #             password=password,
        #             first_name=first_name,
        #             last_name=last_name,
        #             role=role
        #         )
        # except IntegrityError:
        #     form.add_error('username', 'This username is already taken.')
        #     return render(request, 'accounts/register_user.html', {'form': form})
        # except ValidationError as e:
        #     for field, errors in e.message_dict.items():
        #         for error in errors:
        #             form.add_error(field, error)
        #     return render(request, 'accounts/register_user.html', {'form': form})

        # Redirect based on role
            if role == 'freelancer':
                messages.success(request, 'You have been successfully registered and logged in as a freelancer.')
                return redirect('accounts:freelancer_create_profile')
            elif role == 'client':
                messages.success(request, 'You have been successfully registered and logged in as a client.')
                return redirect('accounts:client_create_profile')

            # Fallback redirect
            messages.success(request, 'You have been successfully registered and logged in.')
            return redirect('accounts:home')

        else:
            messages.error(request, 'Registration failed. Please correct the errors below.')
            return render(request, 'accounts/register_user.html', {'form': form})

    else:
        form = UserRegisterForm()
    return render(request, 'accounts/register_user.html', {'form': form})


@sensitive_endpoint(rate='10/m')
@transaction.atomic
def login_user(request):
    """
    User login view with rate limiting to prevent brute force attacks.
    """
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            # username = form.cleaned_data.get('username')
            # password = form.cleaned_data.get('password')
            user = form.get_user()
            
            # if user is not None:
            login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            
            # Redirect based on role
            if user.role == 'freelancer':
                # messages.success(request, 'Login was successful welcome back {user.username}.')
                return redirect('freelancer_dashboard')
            elif user.role == 'client':
                # messages.success(request, 'Login was successful welcome back {user.username}.')
                return redirect('client_dashboard')
            else:
                
                return redirect('accounts:home_view')
            # else:
            #     messages.error(request, 'Invalid username or password.')
        else:
            messages.error(request, 'Login was unsuccessful. Please try again.')
    else:
        form = AuthenticationForm()
    
    return render(request, 'accounts/login_user.html', {'form': form})
    
    
def logout_user(request):
    """
    User logout view
    """
    logout(request)
    messages.success(request, 'You have been successfully logged out.')
    return redirect('accounts:home_view')


class CustomPasswordResetView(PasswordResetView):
    """
    Custom password reset view
    """
    template_name = 'accounts/password_reset.html'
    email_template_name = 'accounts/password_reset_email.html'
    form_class = UserResetPasswordForm
    success_url = reverse_lazy('accounts:password_reset_done')


class CustomPasswordResetConfirmView(PasswordResetConfirmView):
    """
    Custom password reset confirm view
    """
    template_name = 'accounts/password_reset_confirm.html'
    success_url = reverse_lazy('accounts:password_reset_complete')


@login_required
def profile_view(request):
    """
    View user profile
    """
    return render(request, 'profiles/profile.html')


@role_required('freelancer')
@login_required
def freelancer_create_profile(request):
    """
    Create freelancer profile
    """
    user = request.user
    if FreelancerProfile.objects.filter(user=user).exists():
        messages.info(request, "You have already created a freelancer profile.")
        return redirect('accounts:freelancer_dashboard')

    if request.method == 'POST':
        form = FreelancerProfileCreateForm(request.POST, request.FILES)
        if form.is_valid():
            profile = form.save(commit=False)
            profile.user = user
            profile.save()
            messages.success(request, 'Your freelancer profile has been created successfully!')
            return redirect('accounts:freelancer_dashboard')
    else:
        form = FreelancerProfileCreateForm()
    return render(request, 'profiles/freelance_profile.html', {'form': form})


@role_required('client')
@login_required
def client_create_profile(request):
    """
    Create client profile
    """
    user = request.user
    if ClientProfile.objects.filter(user=user).exists():
        messages.info(request, "You have already created a client profile.")
        return redirect('accounts:client_dashboard')

    if request.method == 'POST':
        form = ClientProfileCreateForm(request.POST, request.FILES)
        if form.is_valid():
            profile = form.save(commit=False)
            profile.user = user
            profile.save()
            messages.success(request, 'Your client profile has been created successfully!')
            return redirect('accounts:client_dashboard')
    else:
        form = ClientProfileCreateForm()
    return render(request, 'profiles/client_profile.html', {'form': form})


@role_required('freelancer', 'client')
@login_required
def update_profile(request):
    """
    Update user profile
    """
    user = request.user
    
    # Initialize forms with current user data
    user_form = UserUpdateForm(instance=user)
    
    # Get or create the appropriate profile
    if user.role == 'freelancer':
        try:
            profile = user.freelancer
        except FreelancerProfile.DoesNotExist:
            profile = FreelancerProfile.objects.create(user=user)
        profile_form = FreelancerProfileUpdateForm(instance=profile)
    else:  # client
        try:
            profile = user.client
        except ClientProfile.DoesNotExist:
            profile = ClientProfile.objects.create(user=user)
        profile_form = ClientProfileUpdateForm(instance=profile)
    
    if request.method == 'POST':
        # Include request.FILES for file uploads
        user_form = UserUpdateForm(request.POST, request.FILES, instance=user)
        
        # Create the appropriate profile form with files
        if user.role == 'freelancer':
            profile_form = FreelancerProfileUpdateForm(
                request.POST, 
                request.FILES,  # Important for file uploads
                instance=profile
            )
        else:  # client
            profile_form = ClientProfileUpdateForm(
                request.POST, 
                request.FILES,  # Important for file uploads
                instance=profile
            )
        
        # Validate both forms
        if user_form.is_valid() and profile_form.is_valid():
            # Save user form first
            user = user_form.save(commit=False)
            
            # Handle avatar upload if present
            avatar_uploaded = 'avatar' in request.FILES
            if avatar_uploaded:
                user.avatar = request.FILES['avatar']
            
            user.save()
            
            # Save profile form
            profile = profile_form.save(commit=False)
            
            # Handle profile picture upload if present
            if avatar_uploaded and hasattr(profile, 'avatar'):
                profile.avatar = request.FILES['avatar']
            
            profile.save()
            
            if avatar_uploaded:
                messages.success(request, 'Your avatar was updated successfully.')
            else:
                messages.success(request, 'Your profile has been updated successfully!')
            return redirect('accounts:profile')
        else:
            # Add form errors to messages
            for field, errors in user_form.errors.items():
                for error in errors:
                    messages.error(request, f"Error in {field}: {error}")
            
            for field, errors in profile_form.errors.items():
                for error in errors:
                    messages.error(request, f"Error in {field}: {error}")
            # If avatar was posted but validation failed, add a clear warning
            if 'avatar' in request.FILES:
                messages.warning(request, 'Avatar not updated due to validation errors. Please check the allowed formats (JPEG/PNG) and max size (2MB).')
    
    context = {
        'user_form': user_form,
        'profile_form': profile_form,
        'user': user  # Make sure user is passed to the template
    }
    
    return render(request, 'accounts/update_profile.html', context)


def generate_reset_url(request):
    
    if request.method == "POST":
        email = request.POST.get('email')
        users = User.objects.filter(email=email)

        if not users.exists():
            messages.error(request, "No user with that email was found.")
        else:
            for user in users:
                domain = "http://127.0.0.1:8000/"
                token = secrets.token_urlsafe(16)
                expiry_date = timezone.now() + timedelta(minutes=5)
                hashed_token = sha1(token.encode()).hexdigest()

                
                ResetToken.objects.create(user=user, token=hashed_token, expiry_date=expiry_date)

                reset_link = f"{domain}takealot/password_reset_user/{user.id}/{token}/"

            messages.success(request, "A password reset link has been sent to your email.")

        return redirect('login_user')

    return render(request, 'accounts/password_reset.html')


def reset_user_password(request):

    if request.method == "POST":
        email = request.POST.get('email')
        try:
            user = User.objects.filter(email=email)
            url = generate_reset_url(request)
            email = EmailMessage("Reset Your Password", f"Click the link to reset your password: {url}")
            email.send()

            messages.success(request, "A password reset link has been sent to your email.")
        except User.DoesNotExist:
            messages.error(request, "No user with that email was found.")
        return redirect('login_user')
    return render(request, 'accounts/password_reset.html')


def password_reset_done(request):
    """
    Password reset done view
    """
    return render(request, 'accounts/password_reset_done.html')


def password_reset_complete(request):
    """
    Password reset complete view
    """
    return render(request, 'accounts/password_reset_complete.html')






