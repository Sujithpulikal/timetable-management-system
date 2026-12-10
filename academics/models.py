from django.core.exceptions import ValidationError
from django.db import models


class Department(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class AcademicYear(models.Model):
    name = models.CharField(max_length=40, unique=True)
    starts_on = models.DateField()
    ends_on = models.DateField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(starts_on__lt=models.F("ends_on")), name="valid_year_dates"),
        ]

    def __str__(self):
        return self.name


class Semester(models.Model):
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT)
    name = models.CharField(max_length=60)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["academic_year", "name"], name="unique_semester_name"),
        ]

    def __str__(self):
        return f"{self.name} · {self.academic_year}"


class ClassSection(models.Model):
    department = models.ForeignKey(Department, on_delete=models.PROTECT)
    semester = models.ForeignKey(Semester, on_delete=models.PROTECT)
    name = models.CharField(max_length=60)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["department", "semester", "name"], name="unique_class_section"),
        ]

    def __str__(self):
        return f"{self.name} · {self.department.code} · {self.semester}"


class Subject(models.Model):
    department = models.ForeignKey(Department, on_delete=models.PROTECT)
    semester = models.ForeignKey(Semester, on_delete=models.PROTECT)
    code = models.CharField(max_length=20)
    name = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["department", "semester", "code"], name="unique_subject_code"),
        ]

    def __str__(self):
        return f"{self.code} · {self.name}"


class Classroom(models.Model):
    name = models.CharField(max_length=60, unique=True)

    def __str__(self):
        return self.name


class TimeSlot(models.Model):
    starts_at = models.TimeField()
    ends_at = models.TimeField()

    class Meta:
        ordering = ["starts_at", "ends_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(starts_at__lt=models.F("ends_at")), name="valid_slot_range"),
            models.UniqueConstraint(fields=["starts_at", "ends_at"], name="unique_slot_range"),
        ]

    def __str__(self):
        return f"{self.starts_at:%H:%M}–{self.ends_at:%H:%M}"


class TeachingAssignment(models.Model):
    teacher = models.ForeignKey("accounts.TeacherProfile", on_delete=models.PROTECT)
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT)
    class_section = models.ForeignKey(ClassSection, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["teacher", "subject", "class_section"], name="unique_teaching_assignment"),
        ]

    def clean(self):
        if self.subject_id and self.class_section_id:
            section = self.class_section
            if (self.subject.semester_id, self.subject.department_id) != (section.semester_id, section.department_id):
                raise ValidationError({"subject": "Select a subject in the class department and semester."})

    def __str__(self):
        return f"{self.teacher} · {self.subject.code} · {self.class_section.name}"
