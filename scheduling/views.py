import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.access import admin_required
from accounts.models import User

from .forms import EntryForm, ScheduleFilters, TimetableForm
from .models import Timetable, TimetableEntry
from .services import (
    check_timetable_change, lock_semesters, publish, require_draft, schedule_write,
    visible_entries, visible_timetables,
)


def schedule_results(request, pk):
    timetables = visible_timetables(request.user)
    timetable = get_object_or_404(timetables, pk=pk) if pk is not None else None
    admin = request.user.role == User.Role.ADMIN
    form = ScheduleFilters(request.GET or None, timetables=timetables, admin=admin)
    entries = visible_entries(request.user)
    if timetable:
        entries = entries.filter(timetable=timetable)
    if form.is_bound:
        if not form.is_valid():
            return timetable, timetables.none(), entries.none(), form
        filters = form.cleaned_data
        for name in ("semester", "class_section"):
            if filters.get(name):
                timetables = timetables.filter(**{name: filters[name]})
                entries = entries.filter(**{f"timetable__{name}": filters[name]})
        for name in ("teacher", "classroom", "weekday"):
            if filters.get(name):
                entries = entries.filter(**{name: filters[name]})
        if filters.get("search"):
            term = filters["search"]
            entries = entries.filter(
                Q(subject__name__icontains=term) | Q(subject__code__icontains=term)
                | Q(timetable__class_section__name__icontains=term) | Q(classroom__name__icontains=term)
                | Q(teacher__user__first_name__icontains=term) | Q(teacher__user__last_name__icontains=term)
                | Q(teacher__user__username__icontains=term)
            )
        if any(filters.get(name) for name in ("teacher", "classroom", "weekday", "search")):
            timetables = timetables.filter(pk__in=entries.order_by().values("timetable_id"))
    return timetable, timetables, entries, form


@login_required
@require_GET
def schedule(request, pk=None):
    timetable, timetables, entries, form = schedule_results(request, pk)
    admin = request.user.role == User.Role.ADMIN
    weekdays = dict(TimetableEntry.Weekday.choices)
    rows = {}
    for entry in entries:
        key = (entry.time_slot.starts_at, entry.time_slot.ends_at)
        columns = rows.setdefault(key, {day: [] for day in weekdays})
        columns[entry.weekday].append(entry)
    grid = [(starts, ends, rows[(starts, ends)].values()) for starts, ends in sorted(rows)]
    return render(request, "scheduling/schedule.html", {
        "timetable": timetable, "filters": form, "grid": grid, "days": weekdays.values(),
        "can_edit": admin and timetable and timetable.status == Timetable.Status.DRAFT,
        "timetables": timetables.select_related(
            "class_section__department", "class_section__semester__academic_year",
        ).order_by("-semester__academic_year__starts_on", "class_section__name") if admin and not timetable else [],
    })


def csv_cell(value):
    text = str(value)
    if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n")):
        return "'" + text
    return text


@login_required
@require_GET
def export_csv(request, pk=None):
    _, _, entries, form = schedule_results(request, pk)
    if form.is_bound and form.errors:
        return HttpResponseBadRequest("Invalid schedule filters.")
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="timetable.csv"'
    writer = csv.writer(response)
    writer.writerow(("Semester", "Class", "Weekday", "Start", "End", "Subject", "Teacher", "Room"))
    for entry in entries:
        writer.writerow(map(csv_cell, (
            entry.timetable.semester, entry.timetable.class_section, entry.get_weekday_display(),
            entry.time_slot.starts_at, entry.time_slot.ends_at, entry.subject, entry.teacher, entry.classroom,
        )))
    return response


@admin_required
@require_http_methods(["GET", "POST"])
def timetable_edit(request, pk=None):
    if request.method == "POST":
        with schedule_write():
            previous = get_object_or_404(Timetable, pk=pk) if pk else None
            if previous and previous.status != Timetable.Status.DRAFT:
                messages.error(request, "Unpublish this timetable before editing it.")
                return redirect("timetable-detail", pk=pk)
            form = TimetableForm(request.POST, instance=get_object_or_404(Timetable, pk=pk) if pk else None)
            if form.is_valid():
                timetable = form.save(commit=False)
                lock_semesters(timetable.semester_id, previous.semester_id if previous else None)
                try:
                    check_timetable_change(previous, timetable)
                except ValidationError as error:
                    form.add_error(None, error)
                else:
                    timetable.save()
                    messages.success(request, "Timetable saved.")
                    return redirect("timetable-detail", pk=timetable.pk)
    else:
        timetable = get_object_or_404(Timetable, pk=pk) if pk else None
        if timetable and timetable.status != Timetable.Status.DRAFT:
            messages.error(request, "Unpublish this timetable before editing it.")
            return redirect("timetable-detail", pk=pk)
        form = TimetableForm(instance=timetable)
    return render(request, "common/form.html", {
        "title": "Timetable", "editing": bool(pk), "form": form,
        "back_route": "timetable-detail" if pk else "schedule", "back_arg": pk,
    })


@admin_required
@require_http_methods(["GET", "POST"])
def entry_edit(request, pk, entry_pk=None):
    if request.method == "POST":
        with schedule_write():
            timetable = get_object_or_404(Timetable, pk=pk)
            lock_semesters(timetable.semester_id)
            if timetable.status != Timetable.Status.DRAFT:
                messages.error(request, "Unpublish this timetable before editing its entries.")
                return redirect("timetable-detail", pk=pk)
            entry = get_object_or_404(timetable.entries, pk=entry_pk) if entry_pk else None
            form = EntryForm(request.POST, instance=entry, timetable=timetable)
            if form.is_valid():
                form.save()
                messages.success(request, "Entry saved.")
                return redirect("timetable-detail", pk=pk)
    else:
        timetable = get_object_or_404(Timetable, pk=pk)
        if timetable.status != Timetable.Status.DRAFT:
            messages.error(request, "Unpublish this timetable before editing its entries.")
            return redirect("timetable-detail", pk=pk)
        entry = get_object_or_404(timetable.entries, pk=entry_pk) if entry_pk else None
        form = EntryForm(instance=entry, timetable=timetable)
    return render(request, "common/form.html", {
        "title": "Timetable entry", "editing": bool(entry_pk), "form": form,
        "back_route": "timetable-detail", "back_arg": pk,
        "help_text": "Subject and teacher options come from this class’s teaching assignments.",
    })


@admin_required
@require_http_methods(["GET", "POST"])
def schedule_delete(request, pk, entry_pk=None):
    if request.method == "POST":
        with schedule_write():
            timetable = get_object_or_404(Timetable, pk=pk)
            lock_semesters(timetable.semester_id)
            record = get_object_or_404(timetable.entries, pk=entry_pk) if entry_pk else timetable
            try:
                require_draft(timetable)
            except ValidationError as error:
                messages.error(request, error.messages[0])
                return redirect("timetable-detail", pk=pk)
            record.delete()
            messages.success(request, "Record deleted.")
        return redirect("timetable-detail", pk=pk) if entry_pk else redirect("schedule")
    timetable = get_object_or_404(Timetable, pk=pk)
    if timetable.status != Timetable.Status.DRAFT:
        messages.error(request, "Unpublish this timetable before deleting it or its entries.")
        return redirect("timetable-detail", pk=pk)
    record = get_object_or_404(timetable.entries, pk=entry_pk) if entry_pk else timetable
    return render(request, "common/delete.html", {
        "record": record, "back_route": "timetable-detail", "back_arg": pk,
    })


@admin_required
@require_POST
def set_publication(request, pk, published):
    with schedule_write():
        timetable = get_object_or_404(Timetable, pk=pk)
        lock_semesters(timetable.semester_id)
        try:
            if published:
                publish(timetable)
            else:
                timetable.status = Timetable.Status.DRAFT
                timetable.save(update_fields=["status", "updated_at"])
        except ValidationError as error:
            for message in error.messages:
                messages.error(request, message)
        else:
            messages.success(request, "Timetable published." if published else "Timetable unpublished.")
    return redirect("timetable-detail", pk=pk)
