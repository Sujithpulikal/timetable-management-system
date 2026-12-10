from contextlib import contextmanager

from django.core.exceptions import ValidationError
from django.db import connection, transaction

from academics.models import ClassSection, Semester, Subject, TeachingAssignment, TimeSlot
from accounts.models import User

from .models import Timetable, TimetableEntry


@contextmanager
def schedule_write(*semester_ids):
    with transaction.atomic():
        # Master data can affect multiple semesters. All application writers acquire
        # this transaction lock before reading or validating any mutable records.
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [740015, 1])
        lock_semesters(*semester_ids)
        yield


def lock_semesters(*semester_ids):
    list(Semester.objects.select_for_update().filter(pk__in=set(semester_ids)).order_by("pk"))


def require_draft(timetable):
    if timetable.status != Timetable.Status.DRAFT:
        raise ValidationError("Unpublish this timetable before editing or deleting it.")


def check_timetable_change(previous, timetable):
    if previous and timetable.entries.exists() and (
        previous.class_section_id, previous.semester_id
    ) != (timetable.class_section_id, timetable.semester_id):
        raise ValidationError("Remove the entries before moving this timetable to another class or semester.")


def publish(timetable):
    timetable.full_clean()
    if not timetable.entries.exists():
        raise ValidationError("Add at least one entry before publishing.")
    for entry in timetable.entries.all():
        entry.full_clean()
    timetable.status = Timetable.Status.PUBLISHED
    timetable.save(update_fields=["status", "updated_at"])


def check_catalog_change(previous, updated):
    if isinstance(previous, ClassSection) and (
        previous.department_id, previous.semester_id
    ) != (updated.department_id, updated.semester_id):
        if previous.timetable_set.exists() or previous.teachingassignment_set.exists():
            raise ValidationError("Remove linked timetables and teaching assignments before moving this class.")
    if isinstance(previous, Subject) and (
        previous.department_id, previous.semester_id
    ) != (updated.department_id, updated.semester_id):
        if previous.teachingassignment_set.exists() or previous.timetableentry_set.exists():
            raise ValidationError("Remove linked entries and teaching assignments before moving this subject.")
    if isinstance(previous, TeachingAssignment):
        if previous.teacher_id != updated.teacher_id or (
            previous.subject_id, previous.class_section_id
        ) != (updated.subject_id, updated.class_section_id):
            check_catalog_delete(previous)
    if isinstance(previous, TimeSlot) and (
        previous.starts_at, previous.ends_at
    ) != (updated.starts_at, updated.ends_at):
        entries = TimetableEntry.objects.filter(time_slot=previous)
        if entries.filter(timetable__status=Timetable.Status.PUBLISHED).exists():
            raise ValidationError("Unpublish timetables using this slot before changing its hours.")
        lock_semesters(*entries.values_list("timetable__semester_id", flat=True))



def validate_catalog_dependents(record):
    if isinstance(record, TimeSlot):
        for entry in TimetableEntry.objects.filter(time_slot=record):
            entry.full_clean()


def check_catalog_delete(record):
    if isinstance(record, TeachingAssignment) and TimetableEntry.objects.filter(
        timetable__class_section_id=record.class_section_id,
        subject_id=record.subject_id,
        teacher_id=record.teacher_id,
    ).exists():
        raise ValidationError("Remove scheduled entries using this assignment first.")


def visible_timetables(user):
    timetables = Timetable.objects.all()
    if user.role == User.Role.ADMIN:
        return timetables
    timetables = timetables.filter(status=Timetable.Status.PUBLISHED)
    if user.role == User.Role.TEACHER:
        return timetables.filter(entries__teacher__user=user).distinct()
    if user.role == User.Role.STUDENT:
        return timetables.filter(class_section__studentprofile__user=user)
    return timetables.none()


def visible_entries(user):
    entries = TimetableEntry.objects.filter(timetable__in=visible_timetables(user)).select_related(
        "timetable__class_section__department", "timetable__semester__academic_year",
        "time_slot", "subject", "teacher__user", "classroom",
    )
    if user.role == User.Role.TEACHER:
        entries = entries.filter(teacher__user=user)
    return entries.order_by("weekday", "time_slot__starts_at", "time_slot__ends_at", "pk")


def weekly_schedule(entries):
    weekdays = TimetableEntry.Weekday.choices
    agenda = {day: [] for day, _ in weekdays}
    rows = {}
    for entry in entries:
        key = (entry.time_slot.starts_at, entry.time_slot.ends_at)
        columns = rows.setdefault(key, {day: [] for day, _ in weekdays})
        columns[entry.weekday].append(entry)
        agenda[entry.weekday].append(entry)
    return {
        "days": [label for _, label in weekdays],
        "grid": [(starts, ends, rows[(starts, ends)].values()) for starts, ends in sorted(rows)],
        "agenda": [(day, label, agenda[day]) for day, label in weekdays if agenda[day]],
    }
