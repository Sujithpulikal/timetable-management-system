from django import forms
from django.db import models

from accounts.forms import AccountCreateForm, AccountEditForm
from accounts.models import StudentProfile, TeacherProfile, User


def catalog_form(resource, instance=None, data=None):
    if resource.model is User:
        form_class = AccountEditForm if instance else AccountCreateForm
    else:
        widgets = {}
        for name in resource.fields:
            field = resource.model._meta.get_field(name)
            if isinstance(field, models.DateField):
                widgets[name] = forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
            if isinstance(field, models.TimeField):
                widgets[name] = forms.TimeInput(format="%H:%M:%S", attrs={"type": "time", "step": "1"})
        form_class = forms.modelform_factory(resource.model, fields=resource.fields, widgets=widgets)
    form = form_class(data=data, instance=instance)
    if resource.model in (TeacherProfile, StudentProfile):
        role = User.Role.TEACHER if resource.model is TeacherProfile else User.Role.STUDENT
        form.fields["user"].queryset = User.objects.filter(role=role).order_by("username")
    return form
