from django import forms

from academics.models import Classroom, ClassSection, Semester, Subject, TeachingAssignment
from accounts.models import TeacherProfile

from .models import Timetable, TimetableEntry


class TimetableForm(forms.ModelForm):
    class Meta:
        model = Timetable
        fields = ("class_section", "semester")


class EntryForm(forms.ModelForm):
    class Meta:
        model = TimetableEntry
        fields = ("weekday", "time_slot", "subject", "teacher", "classroom")

    def __init__(self, *args, timetable, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.timetable = timetable
        assignments = TeachingAssignment.objects.filter(class_section=timetable.class_section)
        self.fields["subject"].queryset = Subject.objects.filter(
            pk__in=assignments.values("subject_id"),
        ).order_by("code")
        self.fields["teacher"].queryset = TeacherProfile.objects.filter(
            pk__in=assignments.values("teacher_id"),
        ).select_related("user").order_by("user__last_name", "user__username")


class ScheduleFilters(forms.Form):
    search = forms.CharField(required=False, max_length=100)
    class_section = forms.ModelChoiceField(queryset=ClassSection.objects.none(), required=False)
    teacher = forms.ModelChoiceField(queryset=TeacherProfile.objects.none(), required=False)
    classroom = forms.ModelChoiceField(queryset=Classroom.objects.none(), required=False)
    semester = forms.ModelChoiceField(queryset=Semester.objects.none(), required=False)
    weekday = forms.TypedChoiceField(
        choices=[("", "All days"), *TimetableEntry.Weekday.choices], coerce=int, required=False,
    )

    def __init__(self, *args, timetables, admin, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["semester"].queryset = Semester.objects.filter(
            pk__in=timetables.order_by().values("semester_id"),
        ).select_related("academic_year").order_by("-academic_year__starts_on", "name")
        if not admin:
            for field in ("search", "class_section", "teacher", "classroom"):
                self.fields.pop(field)
            return
        self.fields["class_section"].queryset = ClassSection.objects.order_by("name")
        self.fields["teacher"].queryset = TeacherProfile.objects.select_related("user").order_by("user__username")
        self.fields["classroom"].queryset = Classroom.objects.order_by("name")
