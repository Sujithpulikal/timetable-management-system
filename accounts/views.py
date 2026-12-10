from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .forms import TeacherDetailsForm
from .models import User


@login_required
@require_http_methods(["GET", "POST"])
def teacher_details(request):
    if request.user.role != User.Role.TEACHER:
        raise PermissionDenied
    form = TeacherDetailsForm(
        data=request.POST if request.method == "POST" else None,
        instance=request.user,
    )
    if request.method == "POST" and form.is_valid():
        user = form.save(commit=False)
        user.save(update_fields=TeacherDetailsForm.Meta.fields)
        messages.success(request, "Your details were updated.")
        return redirect("teacher-details")
    return render(request, "accounts/teacher_details.html", {
        "form": form, "profile": getattr(request.user, "teacher_profile", None),
    })
