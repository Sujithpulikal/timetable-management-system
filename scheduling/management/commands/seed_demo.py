import os
from datetime import date, time
from getpass import getpass

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from academics.models import (
    AcademicYear, Classroom, ClassSection, Department, Semester, Subject, TeachingAssignment, TimeSlot,
)
from accounts.models import StudentProfile, TeacherProfile, User
from scheduling.models import Timetable, TimetableEntry
from scheduling.services import lock_semesters, publish, schedule_write


class Command(BaseCommand):
    help = "Create fictional academic records and demo accounts for local development."

    def handle(self, *args, **options):
        if not settings.LOCAL_DEVELOPMENT:
            raise CommandError("Demo data requires local development settings.")
        password = os.getenv("TIMETABLE_DEMO_PASSWORD")
        if password is None:
            password = getpass("Password for new demo accounts: ")
            if password != getpass("Confirm demo password: "):
                raise CommandError("The passwords differ.")
        try:
            validate_password(password)
            with schedule_write():
                self.seed(password)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error
        self.stdout.write(self.style.SUCCESS(
            "Demo ready. Teacher logins are demo_teacher, demo_teacher_two and demo_teacher_03 through demo_teacher_20."
        ))

    def account(self, username, role, name, password):
        first, last = name.split()
        user, created = User.objects.get_or_create(username=username, defaults={
            "role": role, "first_name": first, "last_name": last,
        })
        if created:
            validate_password(password, user)
            user.set_password(password)
            user.save(update_fields=["password"])
        elif user.role != role:
            raise CommandError(f"Username {username} belongs to a different account.")
        return user

    def seed(self, password):
        self.account("demo_admin", User.Role.ADMIN, "Morgan Vale", password)
        instructor = self.account("demo_teacher", User.Role.TEACHER, "Avery Reed", password)
        learner = self.account("demo_student", User.Role.STUDENT, "Robin Lane", password)
        department, _ = Department.objects.get_or_create(code="DEMO-EDU", defaults={"name": "Demo Education"})
        year, _ = AcademicYear.objects.get_or_create(name="Demo academic year", defaults={
            "starts_on": date(2026, 7, 1), "ends_on": date(2027, 6, 30),
        })
        semester, _ = Semester.objects.get_or_create(name="Semester 1", academic_year=year)
        lock_semesters(semester.pk)
        section, _ = ClassSection.objects.get_or_create(department=department, semester=semester, name="Demo B.Ed. A")
        teacher, _ = TeacherProfile.objects.get_or_create(user=instructor, defaults={
            "department": department, "employee_id": "DEMO-T001",
        })
        student, _ = StudentProfile.objects.get_or_create(user=learner, defaults={
            "class_section": section, "roll_number": "DEMO-S001",
        })
        if teacher.department_id != department.pk or student.class_section_id != section.pk:
            raise CommandError("Existing demo profiles are assigned to other academic records.")
        room, _ = Classroom.objects.get_or_create(name="Demo Seminar Room")
        timetable, created = Timetable.objects.get_or_create(semester=semester, class_section=section)
        lessons = [
            ("DEMO-101", "Learning and Development", TimetableEntry.Weekday.MONDAY, 9),
            ("DEMO-102", "Classroom Assessment", TimetableEntry.Weekday.WEDNESDAY, 10),
            ("DEMO-101", "Learning and Development", TimetableEntry.Weekday.FRIDAY, 9),
        ]
        for code, title, day, hour in lessons:
            subject, _ = Subject.objects.get_or_create(
                department=department, semester=semester, code=code, defaults={"name": title},
            )
            TeachingAssignment.objects.get_or_create(teacher=teacher, subject=subject, class_section=section)
            if created:
                slot, _ = TimeSlot.objects.get_or_create(starts_at=time(hour), ends_at=time(hour + 1))
                entry = TimetableEntry(
                    timetable=timetable, subject=subject, teacher=teacher,
                    classroom=room, weekday=day, time_slot=slot,
                )
                entry.full_clean()
                entry.save()
        if created:
            publish(timetable)


        second_teacher = self.account("demo_teacher_two", User.Role.TEACHER, "Jordan Ellis", password)
        second_learner = self.account("demo_student_two", User.Role.STUDENT, "Casey Quinn", password)
        second_section, _ = ClassSection.objects.get_or_create(
            department=department, semester=semester, name="Demo B.Ed. B",
        )
        second_profile, _ = TeacherProfile.objects.get_or_create(user=second_teacher, defaults={
            "department": department, "employee_id": "DEMO-T002",
        })
        second_student, _ = StudentProfile.objects.get_or_create(user=second_learner, defaults={
            "class_section": second_section, "roll_number": "DEMO-S002",
        })
        if second_profile.department_id != department.pk or second_student.class_section_id != second_section.pk:
            raise CommandError("Existing demo profiles are assigned to other academic records.")
        second_room, _ = Classroom.objects.get_or_create(name="Demo Teaching Lab")
        second_timetable, created = Timetable.objects.get_or_create(
            semester=semester, class_section=second_section,
        )
        second_subject, _ = Subject.objects.get_or_create(
            department=department, semester=semester, code="DEMO-103", defaults={"name": "Inclusive Teaching"},
        )
        TeachingAssignment.objects.get_or_create(
            teacher=second_profile, subject=second_subject, class_section=second_section,
        )
        if created:
            second_slot, _ = TimeSlot.objects.get_or_create(starts_at=time(9), ends_at=time(10))
            for day in (TimetableEntry.Weekday.MONDAY, TimetableEntry.Weekday.THURSDAY):
                entry = TimetableEntry(
                    timetable=second_timetable, subject=second_subject, teacher=second_profile,
                    classroom=second_room, weekday=day, time_slot=second_slot,
                )
                entry.full_clean()
                entry.save()
            publish(second_timetable)


        unplanned_section, _ = ClassSection.objects.get_or_create(
            department=department, semester=semester, name="Demo B.Ed. Practicum",
        )
        TeachingAssignment.objects.get_or_create(
            teacher=teacher, subject=subject, class_section=unplanned_section,
        )
        self.seed_additional_teachers(password, department, semester)

    def seed_additional_teachers(self, password, department, semester):
        names = (
            "Taylor Brooks", "Sam Harper", "Jamie Flores", "Drew Bennett", "Skyler Hayes", "Riley Morgan",
            "Alex Carter", "Cameron Price", "Jessie Reed", "Blair Martin", "Parker Hill", "Reese Palmer",
            "Sage Warren", "Kendall Blake", "Emerson Shaw", "Ari Cooper", "Finley Ross", "Charlie Bell",
        )
        slot, _ = TimeSlot.objects.get_or_create(starts_at=time(11), ends_at=time(12))
        subject, _ = Subject.objects.get_or_create(
            department=department, semester=semester, code="DEMO-104", defaults={"name": "Teaching Practicum"},
        )
        for group, label in enumerate(("C", "D", "E")):
            section, _ = ClassSection.objects.get_or_create(
                department=department, semester=semester, name=f"Demo B.Ed. {label}",
            )
            room, _ = Classroom.objects.get_or_create(name=f"Demo Practicum Room {label}")
            timetable, created = Timetable.objects.get_or_create(semester=semester, class_section=section)
            for day in TimetableEntry.Weekday:
                index = group * len(TimetableEntry.Weekday) + day.value - 1
                number = index + 3
                user = self.account(f"demo_teacher_{number:02d}", User.Role.TEACHER, names[index], password)
                profile, _ = TeacherProfile.objects.get_or_create(user=user, defaults={
                    "department": department, "employee_id": f"DEMO-T{number:03d}",
                })
                if profile.department_id != department.pk or profile.employee_id != f"DEMO-T{number:03d}":
                    raise CommandError(f"Existing teacher profile for {user.username} belongs to another record.")
                TeachingAssignment.objects.get_or_create(teacher=profile, subject=subject, class_section=section)
                if created:
                    entry = TimetableEntry(
                        timetable=timetable, subject=subject, teacher=profile,
                        classroom=room, weekday=day, time_slot=slot,
                    )
                    entry.full_clean()
                    entry.save()
            if created:
                publish(timetable)
