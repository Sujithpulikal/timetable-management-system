from django.core.exceptions import ValidationError
from django.db import models

from academics.models import TeachingAssignment


class Timetable(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"

    class_section = models.ForeignKey("academics.ClassSection", on_delete=models.PROTECT)
    semester = models.ForeignKey("academics.Semester", on_delete=models.PROTECT)
    status = models.CharField(max_length=9, choices=Status.choices, default=Status.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["class_section", "semester"], name="unique_class_timetable"),
        ]

    def clean(self):
        if self.class_section_id and self.semester_id and self.class_section.semester_id != self.semester_id:
            raise ValidationError({"semester": "Select the semester assigned to the class section."})

    def __str__(self):
        return str(self.class_section)


class TimetableEntry(models.Model):
    class Weekday(models.IntegerChoices):
        MONDAY = 1, "Monday"
        TUESDAY = 2, "Tuesday"
        WEDNESDAY = 3, "Wednesday"
        THURSDAY = 4, "Thursday"
        FRIDAY = 5, "Friday"
        SATURDAY = 6, "Saturday"

    timetable = models.ForeignKey(Timetable, on_delete=models.CASCADE, related_name="entries")
    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    time_slot = models.ForeignKey("academics.TimeSlot", on_delete=models.PROTECT)
    subject = models.ForeignKey("academics.Subject", on_delete=models.PROTECT)
    teacher = models.ForeignKey("accounts.TeacherProfile", on_delete=models.PROTECT)
    classroom = models.ForeignKey("academics.Classroom", on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["weekday", "teacher"]),
            models.Index(fields=["weekday", "classroom"]),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(weekday__range=(1, 6)), name="valid_weekday"),
        ]

    def clean(self):
        if not all((self.timetable_id, self.time_slot_id, self.subject_id, self.teacher_id, self.classroom_id)):
            return
        section = self.timetable.class_section
        if (self.subject.semester_id, self.subject.department_id) != (section.semester_id, section.department_id):
            raise ValidationError({"subject": "Select a subject in the class department and semester."})
        if not TeachingAssignment.objects.filter(
            class_section=section, subject_id=self.subject_id, teacher_id=self.teacher_id,
        ).exists():
            raise ValidationError({"teacher": "Assign this teacher to the subject and class first."})

        slot = self.time_slot
        overlaps = type(self).objects.filter(
            timetable__semester_id=self.timetable.semester_id,
            weekday=self.weekday,
            time_slot__starts_at__lt=slot.ends_at,
            time_slot__ends_at__gt=slot.starts_at,
        ).exclude(pk=self.pk)
        errors = {}
        if overlaps.filter(timetable__class_section=section).exists():
            errors["time_slot"] = "The class already has a lesson during this time."
        if overlaps.filter(teacher_id=self.teacher_id).exists():
            errors["teacher"] = "The teacher already has a lesson during this time."
        if overlaps.filter(classroom_id=self.classroom_id).exists():
            errors["classroom"] = "The room is already booked during this time."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.get_weekday_display()} · {self.time_slot} · {self.subject.code}"
