from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User


class AccountCreateForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email", "role")


class AccountEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email", "role", "is_active")

    def clean(self):
        data = super().clean()
        user = self.instance
        if data.get("role") != user.role and (
            user.is_superuser or hasattr(user, "teacher_profile") or hasattr(user, "student_profile")
        ):
            self.add_error("role", "Remove the linked profile before changing the role. Superusers remain administrators.")
        return data


class TeacherDetailsForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")
