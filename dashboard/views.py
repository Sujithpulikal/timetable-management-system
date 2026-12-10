from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_GET

from academics.models import ClassSection, Subject
from accounts.models import StudentProfile, TeacherProfile, User
from scheduling.services import visible_entries, visible_timetables


@login_required
@require_GET
def dashboard(request):
    user = request.user
    timetables = visible_timetables(user)
    entries = visible_entries(user)
    if user.role == User.Role.ADMIN:
        cards = [
            ("Teachers", TeacherProfile.objects.count(), "teachers"),
            ("Students", StudentProfile.objects.count(), "students"),
            ("Class sections", ClassSection.objects.count(), "classes"),
            ("Subjects", Subject.objects.count(), "subjects"),
            ("Timetable entries", entries.count(), None),
        ]
    else:
        cards = [
            ("Weekly lessons", entries.count(), None),
            ("Published timetables", timetables.count(), None),
        ]
    return render(request, "dashboard/home.html", {
        "cards": cards, "entries": entries[:6], "role": user.get_role_display(),
    })


@require_GET
def home(request):
    return render(request, "dashboard/landing.html")
