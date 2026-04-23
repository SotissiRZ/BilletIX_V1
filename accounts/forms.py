from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from .models import User

class RegisterForm(UserCreationForm):
    first_name = forms.CharField(max_length=50, required=True, label='Prénom')
    last_name = forms.CharField(max_length=50, required=True, label='Nom')
    email = forms.EmailField(required=True, label='Email')
    phone = forms.CharField(max_length=20, required=False, label='Téléphone')
    role = forms.ChoiceField(choices=[('buyer','Acheteur'),('organizer','Organisateur')], label='Je suis')

    class Meta:
        model = User
        fields = ('first_name','last_name','email','phone','username','password1','password2','role')

class LoginForm(AuthenticationForm):
    pass

class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name','last_name','email','phone','avatar')
