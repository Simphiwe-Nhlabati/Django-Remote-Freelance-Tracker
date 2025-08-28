from django.contrib.auth.forms import UserCreationForm, PasswordResetForm, AuthenticationForm
from django import forms
from django.contrib.auth import get_user_model
from .models import FreelancerProfile, ClientProfile

User = get_user_model()


class UserRegisterForm(UserCreationForm):
    
    ROLE_CHOICES = [
        ('freelancer', 'Freelancer'),
        ('client', 'Client'),
    ]
    
    role = forms.ChoiceField(
        choices=ROLE_CHOICES,
        required=True
    )
    
    username = forms.CharField(
        max_length=150,
        required=True,
        error_messages={'required': 'This field is required.'}
    )
    
    class Meta:
        model = User
        fields = ['username',
                  'email',
                  'first_name',
                  'last_name',
                  'password1',
                  'password2',
                  'role'
                  ]

    def save(self, commit=True):
        user = super().save(commit=False)
        # Explicitly set additional fields that UserCreationForm won't set
        user.role = self.cleaned_data['role']
        user.email = self.cleaned_data.get('email', '')
        user.first_name = self.cleaned_data.get('first_name', '')
        user.last_name = self.cleaned_data.get('last_name', '')
        if commit:
            user.save()
        return user

    def __init__(self, *args, **kwargs):
        super(UserRegisterForm, self).__init__(*args, **kwargs)
        
        tw_input = 'block w-full rounded-md border-gray-300 focus:border-indigo-500 focus:ring-indigo-500 text-gray-900 placeholder-gray-400 shadow-sm'
        tw_select = 'block w-full rounded-md border-gray-300 bg-white focus:border-indigo-500 focus:ring-indigo-500 text-gray-900 shadow-sm'
        
        self.fields['username'].widget.attrs['class'] = tw_input
        self.fields['username'].widget.attrs['placeholder'] = 'Enter your username'
        self.fields['username'].label = 'Username'
        self.fields['username'].help_text = 'Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only.'
        
        self.fields['email'].widget.attrs['class'] = tw_input
        self.fields['email'].widget.attrs['placeholder'] = 'Enter your email'
        self.fields['email'].label = 'Email'
        self.fields['email'].required = True
        self.fields['email'].help_text = 'Required. Enter a valid email address.'
        
        self.fields['first_name'].widget.attrs['class'] = tw_input
        self.fields['first_name'].widget.attrs['placeholder'] = 'Enter your first name'
        self.fields['first_name'].label = 'First Name'
        
        self.fields['last_name'].widget.attrs['class'] = tw_input
        self.fields['last_name'].widget.attrs['placeholder'] = 'Enter your last name'
        self.fields['last_name'].label = 'Last Name'
        
        self.fields['password1'].widget.attrs['class'] = tw_input
        self.fields['password1'].widget.attrs['placeholder'] = 'Enter your password'
        self.fields['password1'].label = 'Password'
        self.fields['password1'].help_text = 'Required. 8 characters or more. Letters, digits and @/./+/-/_ only.'
        
        self.fields['password2'].widget.attrs['class'] = tw_input
        self.fields['password2'].widget.attrs['placeholder'] = 'Confirm your password'
        self.fields['password2'].label = 'Confirm Password'
        self.fields['password2'].help_text = 'The password should match each other.'
        
        self.fields['role'].widget.attrs['class'] = tw_select
        self.fields['role'].widget.attrs['placeholder'] = 'Select your role'
        self.fields['role'].label = 'Role'
        self.fields['role'].help_text = 'Select your role.'
        
        
class UserLoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super(UserLoginForm, self).__init__(*args, **kwargs)
        
        tw_input = 'block w-full rounded-md border-gray-300 focus:border-indigo-500 focus:ring-indigo-500 text-gray-900 placeholder-gray-400 shadow-sm'
        
        self.fields['username'].widget.attrs['class'] = tw_input
        self.fields['username'].widget.attrs['placeholder'] = 'Enter your username'
        self.fields['username'].label = 'Username'
        
        self.fields['password'].widget.attrs['class'] = tw_input
        self.fields['password'].widget.attrs['placeholder'] = 'Enter your password'
        self.fields['password'].label = 'Password'


class UserResetPasswordForm(PasswordResetForm):
    class Meta:
        model = User
        fields = ('email',)
        
    def __init__(self, *args, **kwargs):
        super(UserResetPasswordForm, self).__init__(*args, **kwargs)
        
        tw_input = 'block w-full rounded-md border-gray-300 focus:border-indigo-500 focus:ring-indigo-500 text-gray-900 placeholder-gray-400 shadow-sm'
        self.fields['email'].widget.attrs['class'] = tw_input
        self.fields['email'].widget.attrs['placeholder'] = 'Enter your email'
        self.fields['email'].label = 'Email'


class FreelancerProfileCreateForm(forms.ModelForm):
    class Meta:
        model = FreelancerProfile
        fields = ['business_name', 
                  'website', 
                  'bio', 
                  'city', 
                  'country', 
                  'avatar', 
                  'hourly_rate', 
                  'skills']
        
    def __init__(self, *args, **kwargs):
        super(FreelancerProfileCreateForm, self).__init__(*args, **kwargs)
        
        tw_input = 'block w-full rounded-md border-gray-300 focus:border-indigo-500 focus:ring-indigo-500 text-gray-900 placeholder-gray-400 shadow-sm'
        tw_select = 'block w-full rounded-md border-gray-300 bg-white focus:border-indigo-500 focus:ring-indigo-500 text-gray-900 shadow-sm'
        tw_textarea = tw_input + ' min-h-[110px]'
        tw_file = 'block w-full text-sm text-gray-900 file:mr-4 file:py-2 file:px-4 file:rounded-md file:border-0 file:text-sm file:font-semibold file:bg-indigo-50 file:text-indigo-700 hover:file:bg-indigo-100'

        self.fields['business_name'].widget.attrs['class'] = tw_input
        self.fields['business_name'].widget.attrs['placeholder'] = 'Enter your business name'
        self.fields['business_name'].label = 'Business Name'
        self.fields['business_name'].help_text = 'Required. Enter your business name.'
        
        self.fields['website'].widget.attrs['class'] = tw_input
        self.fields['website'].widget.attrs['placeholder'] = 'Enter your website'
        self.fields['website'].label = 'Website'
        self.fields['website'].help_text = 'Required. Enter your website.'
        
        self.fields['bio'].widget.attrs['class'] = tw_textarea
        self.fields['bio'].widget.attrs['placeholder'] = 'Enter your bio'
        self.fields['bio'].label = 'Bio'
        self.fields['bio'].help_text = 'Required. Enter your bio.'
        
        self.fields['city'].widget.attrs['class'] = tw_input
        self.fields['city'].widget.attrs['placeholder'] = 'Enter your city'
        self.fields['city'].label = 'City'
        self.fields['city'].help_text = 'Required. Enter your city.'
        
        self.fields['country'].widget.attrs['class'] = tw_input
        self.fields['country'].widget.attrs['placeholder'] = 'Enter your country'
        self.fields['country'].label = 'Country'
        self.fields['country'].help_text = 'Required. Enter your country.'
        
        self.fields['hourly_rate'].widget.attrs['class'] = tw_input
        self.fields['hourly_rate'].widget.attrs['placeholder'] = 'Enter your hourly rate'
        self.fields['hourly_rate'].label = 'Hourly Rate'
        self.fields['hourly_rate'].help_text = 'Required. Enter your hourly rate.'
        
        self.fields['skills'].widget.attrs['class'] = tw_input
        self.fields['skills'].widget.attrs['placeholder'] = 'Enter your skills'
        self.fields['skills'].label = 'Skills'
        self.fields['skills'].help_text = 'Required. Enter your skills.'
        
        self.fields['avatar'].widget.attrs['class'] = tw_file

        for field_name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.Textarea):
                widget.attrs['class'] = tw_textarea
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                widget.attrs['class'] = tw_select
            elif isinstance(widget, forms.FileInput):
                widget.attrs['class'] = tw_file
            else:
                widget.attrs['class'] = tw_input
            if field_name not in ['avatar', 'website']:
                field.required = False


class ClientProfileCreateForm(forms.ModelForm):
    class Meta:
        model = ClientProfile
        fields = ['company_name', 
                  'company_registration_number', 
                  'industry', 
                  'website', 
                  'company_description', 
                  'billing_city', 
                  'contact_person', 
                  'avatar']
        
    def __init__(self, *args, **kwargs):
        super(ClientProfileCreateForm, self).__init__(*args, **kwargs)
        
        tw_input = 'block w-full rounded-md border-gray-300 focus:border-indigo-500 focus:ring-indigo-500 text-gray-900 placeholder-gray-400 shadow-sm'
        tw_select = 'block w-full rounded-md border-gray-300 bg-white focus:border-indigo-500 focus:ring-indigo-500 text-gray-900 shadow-sm'
        tw_textarea = tw_input + ' min-h-[110px]'
        tw_file = 'block w-full text-sm text-gray-900 file:mr-4 file:py-2 file:px-4 file:rounded-md file:border-0 file:text-sm file:font-semibold file:bg-indigo-50 file:text-indigo-700 hover:file:bg-indigo-100'

        self.fields['company_name'].widget.attrs['class'] = tw_input
        self.fields['company_name'].widget.attrs['placeholder'] = 'Enter your company name'
        self.fields['company_name'].label = 'Company Name'
        self.fields['company_name'].help_text = 'Required. Enter your company name.'
        
        self.fields['industry'].widget.attrs['class'] = tw_select
        self.fields['industry'].widget.attrs['placeholder'] = 'Select your industry'
        self.fields['industry'].label = 'Industry'
        self.fields['industry'].help_text = 'Required. Select your industry.'
        
        self.fields['company_description'].widget.attrs['class'] = tw_textarea
        self.fields['company_description'].widget.attrs['placeholder'] = 'Enter your company description'
        self.fields['company_description'].label = 'Company Description'
        self.fields['company_description'].help_text = 'Required. Enter your company description.'
        
        self.fields['billing_city'].widget.attrs['class'] = tw_input
        self.fields['billing_city'].widget.attrs['placeholder'] = 'Enter your billing city'
        self.fields['billing_city'].label = 'Billing City'
        self.fields['billing_city'].help_text = 'Required. Enter your billing city.'
        
        self.fields['contact_person'].widget.attrs['class'] = tw_input
        self.fields['contact_person'].widget.attrs['placeholder'] = 'Enter your contact person'
        self.fields['contact_person'].label = 'Contact Person'
        self.fields['contact_person'].help_text = 'Required. Enter your contact person.'
        
        self.fields['company_registration_number'].widget.attrs['class'] = tw_input
        self.fields['company_registration_number'].widget.attrs['placeholder'] = 'Enter your company registration number'
        self.fields['company_registration_number'].label = 'Company Registration Number'
        self.fields['company_registration_number'].help_text = 'Required. Enter your company registration number.'
        
        self.fields['avatar'].widget.attrs['class'] = tw_file

        for field_name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.Textarea):
                widget.attrs['class'] = tw_textarea
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                widget.attrs['class'] = tw_select
            elif isinstance(widget, forms.FileInput):
                widget.attrs['class'] = tw_file
            else:
                widget.attrs['class'] = tw_input
            if field_name not in ['company_registration_number', 'avatar',]:
                field.required = False


class FreelancerProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = FreelancerProfile
        fields = ['business_name', 
                  'website', 
                  'bio', 
                  'city',
                  'country',
                  'avatar', 
                  'hourly_rate', 
                  'skills']
        
    def __init__(self, *args, **kwargs):
        super(FreelancerProfileUpdateForm, self).__init__(*args, **kwargs)
        
        tw_input = 'block w-full rounded-md border-gray-300 focus:border-indigo-500 focus:ring-indigo-500 text-gray-900 placeholder-gray-400 shadow-sm'
        tw_select = 'block w-full rounded-md border-gray-300 bg-white focus:border-indigo-500 focus:ring-indigo-500 text-gray-900 shadow-sm'
        tw_textarea = tw_input + ' min-h-[110px]'
        tw_file = 'block w-full text-sm text-gray-900 file:mr-4 file:py-2 file:px-4 file:rounded-md file:border-0 file:text-sm file:font-semibold file:bg-indigo-50 file:text-indigo-700 hover:file:bg-indigo-100'

        self.fields['business_name'].widget.attrs['class'] = tw_input
        self.fields['business_name'].widget.attrs['placeholder'] = 'Enter your business name'
        self.fields['business_name'].label = 'Business Name'
        self.fields['business_name'].help_text = 'Required. Enter your business name.'
        
        self.fields['website'].widget.attrs['class'] = tw_input
        self.fields['website'].widget.attrs['placeholder'] = 'Enter your website'
        self.fields['website'].label = 'Website'
        self.fields['website'].help_text = 'Required. Enter your website.'
        
        self.fields['bio'].widget.attrs['class'] = tw_textarea
        self.fields['bio'].widget.attrs['placeholder'] = 'Enter your bio'
        self.fields['bio'].label = 'Bio'
        self.fields['bio'].help_text = 'Required. Enter your bio.'
        
        self.fields['city'].widget.attrs['class'] = tw_input
        self.fields['city'].widget.attrs['placeholder'] = 'Enter your city'
        self.fields['city'].label = 'City'
        self.fields['city'].help_text = 'Required. Enter your city.'
        
        self.fields['country'].widget.attrs['class'] = tw_input
        self.fields['country'].widget.attrs['placeholder'] = 'Enter your country'
        self.fields['country'].label = 'Country'
        self.fields['country'].help_text = 'Required. Enter your country.'
        
        self.fields['hourly_rate'].widget.attrs['class'] = tw_input
        self.fields['hourly_rate'].widget.attrs['placeholder'] = 'Enter your hourly rate'
        self.fields['hourly_rate'].label = 'Hourly Rate'
        self.fields['hourly_rate'].help_text = 'Required. Enter your hourly rate.'
        
        self.fields['skills'].widget.attrs['class'] = tw_input
        self.fields['skills'].widget.attrs['placeholder'] = 'Enter your skills'
        self.fields['skills'].label = 'Skills'
        self.fields['skills'].help_text = 'Required. Enter your skills.'
        
        self.fields['avatar'].widget.attrs['class'] = tw_file

        for field_name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.Textarea):
                widget.attrs['class'] = tw_textarea
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                widget.attrs['class'] = tw_select
            elif isinstance(widget, forms.FileInput):
                widget.attrs['class'] = tw_file
            else:
                widget.attrs['class'] = tw_input
            if field_name not in ['avatar', 'website']:
                field.required = False


class ClientProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = ClientProfile
        fields = ['company_name', 
                  'company_registration_number', 
                  'industry', 
                  'website', 
                  'company_description', 
                  'billing_city', 
                  'contact_person', 
                  'avatar']
        
    def __init__(self, *args, **kwargs):
        super(ClientProfileUpdateForm, self).__init__(*args, **kwargs)
        
        tw_input = 'block w-full rounded-md border-gray-300 focus:border-indigo-500 focus:ring-indigo-500 text-gray-900 placeholder-gray-400 shadow-sm'
        tw_select = 'block w-full rounded-md border-gray-300 bg-white focus:border-indigo-500 focus:ring-indigo-500 text-gray-900 shadow-sm'
        tw_textarea = tw_input + ' min-h-[110px]'
        tw_file = 'block w-full text-sm text-gray-900 file:mr-4 file:py-2 file:px-4 file:rounded-md file:border-0 file:text-sm file:font-semibold file:bg-indigo-50 file:text-indigo-700 hover:file:bg-indigo-100'

        self.fields['company_name'].widget.attrs['class'] = tw_input
        self.fields['company_name'].widget.attrs['placeholder'] = 'Enter your company name'
        self.fields['company_name'].label = 'Company Name'
        self.fields['company_name'].help_text = 'Required. Enter your company name.'
        
        self.fields['industry'].widget.attrs['class'] = tw_select
        self.fields['industry'].widget.attrs['placeholder'] = 'Select your industry'
        self.fields['industry'].label = 'Industry'
        self.fields['industry'].help_text = 'Required. Select your industry.'
        
        self.fields['company_description'].widget.attrs['class'] = tw_textarea
        self.fields['company_description'].widget.attrs['placeholder'] = 'Enter your company description'
        self.fields['company_description'].label = 'Company Description'
        self.fields['company_description'].help_text = 'Required. Enter your company description.'
        
        self.fields['billing_city'].widget.attrs['class'] = tw_input
        self.fields['billing_city'].widget.attrs['placeholder'] = 'Enter your billing city'
        self.fields['billing_city'].label = 'Billing City'
        self.fields['billing_city'].help_text = 'Required. Enter your billing city.'
        
        self.fields['contact_person'].widget.attrs['class'] = tw_input
        self.fields['contact_person'].widget.attrs['placeholder'] = 'Enter your contact person'
        self.fields['contact_person'].label = 'Contact Person'
        self.fields['contact_person'].help_text = 'Required. Enter your contact person.'
        
        self.fields['company_registration_number'].widget.attrs['class'] = tw_input
        self.fields['company_registration_number'].widget.attrs['placeholder'] = 'Enter your company registration number'
        self.fields['company_registration_number'].label = 'Company Registration Number'
        self.fields['company_registration_number'].help_text = 'Required. Enter your company registration number.'
        
        self.fields['avatar'].widget.attrs['class'] = tw_file

        for field_name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.Textarea):
                widget.attrs['class'] = tw_textarea
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                widget.attrs['class'] = tw_select
            elif isinstance(widget, forms.FileInput):
                widget.attrs['class'] = tw_file
            else:
                widget.attrs['class'] = tw_input
            if field_name not in ['company_registration_number', 'avatar',]:
                field.required = False


class UserUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'phone_number', 'avatar']
        
    def __init__(self, *args, **kwargs):
        super(UserUpdateForm, self).__init__(*args, **kwargs)
        
        tw_input = 'block w-full rounded-md border-gray-300 focus:border-indigo-500 focus:ring-indigo-500 text-gray-900 placeholder-gray-400 shadow-sm'
        tw_file = 'block w-full text-sm text-gray-900 file:mr-4 file:py-2 file:px-4 file:rounded-md file:border-0 file:text-sm file:font-semibold file:bg-indigo-50 file:text-indigo-700 hover:file:bg-indigo-100'

        for field_name, field in self.fields.items():
            if field_name != 'avatar':
                field.widget.attrs['class'] = tw_input
            else:
                field.widget.attrs['class'] = tw_file
        # Make email required on profile updates as well
        if 'email' in self.fields:
            self.fields['email'].required = True