from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from academics.models import ClassSection, TeachingAssignment, TimeSlot
from accounts.models import User

from .forms import EntryForm, TimetableForm
from .models import Timetable, TimetableEntry
from .services import lock_semesters, schedule_write, weekly_grid


class StaffTimetableForm(TimetableForm):
    class Meta(TimetableForm.Meta):
        fields = ("class_section",)

    def clean_class_section(self):
        section = self.cleaned_data["class_section"]
        if Timetable.objects.filter(class_section=section, semester=section.semester).exists():
            raise forms.ValidationError("This class already has a timetable. Open it from Staff scheduling.")
        return section


class StaffSlotForm(forms.ModelForm):
    class Meta:
        model = TimeSlot
        fields = ("starts_at", "ends_at")
        widgets = {field: forms.TimeInput(attrs={"type": "time"}) for field in fields}


def teacher_scope(user):
    if user.role != User.Role.TEACHER:
        raise PermissionDenied
    assignments = TeachingAssignment.objects.filter(teacher__user=user)
    return ClassSection.objects.filter(pk__in=assignments.values("class_section_id"))


@login_required
@require_GET
def staff_schedule(request, pk=None):
    sections = teacher_scope(request.user)
    timetables = Timetable.objects.filter(class_section__in=sections).select_related(
        "class_section__department", "class_section__semester__academic_year",
    )
    timetable = get_object_or_404(timetables, pk=pk) if pk else None
    entries = TimetableEntry.objects.none()
    if timetable:
        entries = timetable.entries.filter(teacher__user=request.user).select_related(
            "time_slot", "subject", "classroom",
        ).order_by("weekday", "time_slot__starts_at")
    days, grid = weekly_grid(entries)
    return render(request, "scheduling/staff.html", {
        "timetables": timetables.order_by("class_section__name"),
        "timetable": timetable, "grid": grid, "days": days, "staff_mode": True,
        "can_edit": timetable and timetable.status == Timetable.Status.DRAFT,
    })


@login_required
@require_http_methods(["GET", "POST"])
def staff_create_timetable(request):
    def make_form(data=None):
        form = StaffTimetableForm(data=data)
        form.fields["class_section"].queryset = teacher_scope(request.user)
        return form

    if request.method == "POST":
        with schedule_write():
            form = make_form(request.POST)
            if form.is_valid():
                timetable = form.save(commit=False)
                timetable.semester = timetable.class_section.semester
                lock_semesters(timetable.semester_id)
                timetable.full_clean()
                timetable.save()
                messages.success(request, "Draft created. Add lessons for your assigned subjects.")
                return redirect("staff-timetable", pk=timetable.pk)
    else:
        form = make_form()
    return render(request, "common/form.html", {
        "form": form, "title": "Class timetable", "back_route": "staff-schedule",
    })


@login_required
@require_http_methods(["GET", "POST"])
def staff_entry(request, pk, entry_pk=None):
    def load_form(data=None):
        timetable = get_object_or_404(
            Timetable.objects.filter(class_section__in=teacher_scope(request.user)), pk=pk,
        )
        if timetable.status != Timetable.Status.DRAFT:
            raise PermissionDenied
        teacher = request.user.teacher_profile
        entries = timetable.entries.filter(teacher=teacher)
        entry = get_object_or_404(entries, pk=entry_pk) if entry_pk else TimetableEntry(teacher=teacher)
        # A disabled field ignores posted values and still accepts teacher conflict errors.
        form = EntryForm(data=data, instance=entry, timetable=timetable)
        teacher_field = form.fields["teacher"]
        teacher_field.queryset = teacher_field.queryset.filter(pk=teacher.pk)
        teacher_field.disabled = True
        teacher_field.widget = forms.HiddenInput()
        form.fields["subject"].queryset = form.fields["subject"].queryset.filter(
            pk__in=TeachingAssignment.objects.filter(
                teacher=teacher, class_section=timetable.class_section,
            ).values("subject_id"),
        )
        return timetable, form

    if request.method == "POST":
        with schedule_write():
            timetable, form = load_form(request.POST)
            lock_semesters(timetable.semester_id)
            if form.is_valid():
                form.save()
                messages.success(request, "Lesson saved to the draft timetable.")
                return redirect("staff-timetable", pk=pk)
    else:
        timetable, form = load_form()
    return render(request, "common/form.html", {
        "form": form, "title": "Lesson", "editing": bool(entry_pk),
        "back_route": "staff-timetable", "back_arg": pk,
    })


@login_required
@require_http_methods(["GET", "POST"])
def staff_slot(request):
    teacher_scope(request.user)
    if request.method == "POST":
        with schedule_write():
            form = StaffSlotForm(request.POST)
            if form.is_valid():
                form.save()
                messages.success(request, "Time slot added. You can now select it when adding a lesson.")
                return redirect("staff-schedule")
    else:
        form = StaffSlotForm()
    return render(request, "common/form.html", {
        "form": form, "title": "Time slot", "back_route": "staff-schedule",
        "help_text": "New slots are available in timetable entry forms. Existing slots can be changed by an administrator.",
    })


@login_required
@require_http_methods(["GET", "POST"])
def staff_delete_entry(request, pk, entry_pk):
    def owned_draft_entry():
        entry = get_object_or_404(
            TimetableEntry.objects.select_related("timetable").filter(
                timetable_id=pk, timetable__class_section__in=teacher_scope(request.user),
                teacher__user=request.user,
            ), pk=entry_pk,
        )
        if entry.timetable.status != Timetable.Status.DRAFT:
            raise PermissionDenied
        return entry

    if request.method == "POST":
        with schedule_write():
            entry = owned_draft_entry()
            lock_semesters(entry.timetable.semester_id)
            entry.delete()
        messages.success(request, "Lesson deleted.")
        return redirect("staff-timetable", pk=pk)
    return render(request, "common/delete.html", {
        "record": owned_draft_entry(), "back_route": "staff-timetable", "back_arg": pk,
    })
