import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import date, time
from io import StringIO
from threading import Barrier

from django.core.exceptions import ValidationError
from django.db import connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from academics.models import (
    AcademicYear, Classroom, ClassSection, Department, Semester, Subject, TeachingAssignment, TimeSlot,
)
from accounts.models import StudentProfile, TeacherProfile, User

from .models import Timetable, TimetableEntry


def create_schedule_fixture(target):
    target.admin = User.objects.create_superuser("admin")
    target.teacher_user = User.objects.create_user("teacher", role=User.Role.TEACHER)
    target.other_teacher_user = User.objects.create_user("other_teacher", role=User.Role.TEACHER)
    target.student = User.objects.create_user("student", role=User.Role.STUDENT)
    target.other_student = User.objects.create_user("other_student", role=User.Role.STUDENT)
    target.department = Department.objects.create(code="EDU", name="Education")
    year = AcademicYear.objects.create(name="2026", starts_on=date(2026, 1, 1), ends_on=date(2026, 12, 31))
    target.semester = Semester.objects.create(academic_year=year, name="Semester 1")
    target.section = ClassSection.objects.create(department=target.department, semester=target.semester, name="Class A")
    target.other_section = ClassSection.objects.create(department=target.department, semester=target.semester, name="Class B")
    target.teacher = TeacherProfile.objects.create(user=target.teacher_user, department=target.department, employee_id="T1")
    target.other_teacher = TeacherProfile.objects.create(
        user=target.other_teacher_user, department=target.department, employee_id="T2",
    )
    StudentProfile.objects.create(user=target.student, class_section=target.section, roll_number="S1")
    StudentProfile.objects.create(user=target.other_student, class_section=target.other_section, roll_number="S2")
    target.subject = Subject.objects.create(department=target.department, semester=target.semester, code="ED101", name="Pedagogy")
    target.room = Classroom.objects.create(name="R1")
    target.other_room = Classroom.objects.create(name="R2")
    target.slot = TimeSlot.objects.create(starts_at=time(9), ends_at=time(10))
    target.overlap = TimeSlot.objects.create(starts_at=time(9, 30), ends_at=time(10, 30))
    target.adjacent = TimeSlot.objects.create(starts_at=time(10), ends_at=time(11))
    target.timetable = Timetable.objects.create(class_section=target.section, semester=target.semester)
    target.other_timetable = Timetable.objects.create(class_section=target.other_section, semester=target.semester)
    for teacher in (target.teacher, target.other_teacher):
        for section in (target.section, target.other_section):
            TeachingAssignment.objects.create(teacher=teacher, subject=target.subject, class_section=section)
    target.original = TimetableEntry.objects.create(
        timetable=target.timetable, weekday=1, time_slot=target.slot,
        subject=target.subject, teacher=target.teacher, classroom=target.room,
    )


class ScheduleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        create_schedule_fixture(cls)

    def entry(self, **overrides):
        return TimetableEntry(**{
            "timetable": self.timetable, "weekday": 1, "time_slot": self.overlap,
            "subject": self.subject, "teacher": self.teacher, "classroom": self.room, **overrides,
        })

    def test_distinct_overlapping_slot_ids(self):
        cases = [
            ({"teacher": self.other_teacher, "classroom": self.other_room}, "time_slot"),
            ({"timetable": self.other_timetable, "classroom": self.other_room}, "teacher"),
            ({"timetable": self.other_timetable, "teacher": self.other_teacher}, "classroom"),
        ]
        for overrides, key in cases:
            with self.subTest(key=key), self.assertRaises(ValidationError) as caught:
                self.entry(**overrides).full_clean()
            self.assertEqual(list(caught.exception.message_dict), [key])

    def test_adjacent_times_different_days_and_self_edit(self):
        self.entry(time_slot=self.adjacent).full_clean()
        self.entry(weekday=2).full_clean()
        self.original.full_clean()

    def test_invalid_range_and_unassigned_teacher(self):
        with self.assertRaises(ValidationError):
            TimeSlot(starts_at=time(11), ends_at=time(10)).full_clean()
        TeachingAssignment.objects.filter(teacher=self.other_teacher, class_section=self.section).delete()
        with self.assertRaises(ValidationError) as caught:
            self.entry(teacher=self.other_teacher, weekday=2).full_clean()
        self.assertIn("teacher", caught.exception.message_dict)

    def test_entry_post_validates_and_edit_excludes_itself(self):
        self.client.force_login(self.admin)
        data = {
            "weekday": 1, "time_slot": self.overlap.pk, "subject": self.subject.pk,
            "teacher": self.teacher.pk, "classroom": self.room.pk,
        }
        create = reverse("entry-create", args=[self.timetable.pk])
        response = self.client.post(create, data)
        self.assertContains(response, "The class already has a lesson")
        self.assertEqual(self.timetable.entries.count(), 1)
        edit = reverse("entry-edit", args=[self.timetable.pk, self.original.pk])
        self.assertRedirects(self.client.post(edit, data), reverse("timetable-detail", args=[self.timetable.pk]))
        self.original.refresh_from_db()
        self.assertEqual(self.original.time_slot, self.overlap)

    def test_draft_slot_change_rolls_back_conflict(self):
        self.entry(timetable=self.other_timetable, time_slot=self.adjacent).save()
        self.client.force_login(self.admin)
        response = self.client.post(reverse("catalog-edit", args=["slots", self.adjacent.pk]), {
            "starts_at": "09:55", "ends_at": "11:05",
        })
        self.assertContains(response, "The teacher already has a lesson")
        self.adjacent.refresh_from_db()
        self.assertEqual(self.adjacent.starts_at, time(10))

    def test_assignment_in_use_cannot_be_deleted(self):
        assignment = TeachingAssignment.objects.get(teacher=self.teacher, class_section=self.section)
        self.client.force_login(self.admin)
        response = self.client.post(reverse("catalog-delete", args=["assignments", assignment.pk]), follow=True)
        self.assertContains(response, "Remove scheduled entries using this assignment first.")
        self.assertTrue(TeachingAssignment.objects.filter(pk=assignment.pk).exists())

    def test_publication_and_protected_edits(self):
        self.client.force_login(self.admin)
        publish_url = reverse("timetable-publish", args=[self.timetable.pk])
        self.assertEqual(self.client.get(publish_url).status_code, 405)
        self.assertEqual(self.client.post(publish_url).status_code, 302)
        self.timetable.refresh_from_db()
        self.assertEqual(self.timetable.status, Timetable.Status.PUBLISHED)
        self.client.post(reverse("entry-delete", args=[self.timetable.pk, self.original.pk]))
        self.assertTrue(TimetableEntry.objects.filter(pk=self.original.pk).exists())
        self.client.post(reverse("timetable-unpublish", args=[self.timetable.pk]))
        self.timetable.refresh_from_db()
        self.assertEqual(self.timetable.status, Timetable.Status.DRAFT)
        self.client.post(reverse("entry-delete", args=[self.timetable.pk, self.original.pk]))
        self.assertFalse(TimetableEntry.objects.filter(pk=self.original.pk).exists())

    def test_private_and_draft_routes(self):
        detail = reverse("timetable-detail", args=[self.timetable.pk])
        export = reverse("timetable-export", args=[self.timetable.pk])
        for user in (self.student, self.teacher_user):
            self.client.force_login(user)
            self.assertEqual(self.client.get(detail).status_code, 404)
            self.assertEqual(self.client.get(export).status_code, 404)
            self.assertEqual(self.client.post(reverse("timetable-publish", args=[self.timetable.pk])).status_code, 403)
        Timetable.objects.filter(pk=self.timetable.pk).update(status=Timetable.Status.PUBLISHED)
        for user in (self.other_student, self.other_teacher_user):
            self.client.force_login(user)
            self.assertEqual(self.client.get(detail).status_code, 404)
            self.assertEqual(self.client.get(export).status_code, 404)
        self.client.force_login(self.student)
        self.assertContains(self.client.get(detail), self.subject.name)

    def test_csv_respects_teacher_scope_and_filters(self):
        self.entry(weekday=2, teacher=self.other_teacher).save()
        Timetable.objects.filter(pk=self.timetable.pk).update(status=Timetable.Status.PUBLISHED)
        self.client.force_login(self.teacher_user)
        response = self.client.get(reverse("schedule-export"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        rows = list(csv.reader(StringIO(response.content.decode())))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][2], "Monday")
        self.assertEqual(rows[1][6], self.teacher_user.username)
        response = self.client.get(reverse("schedule-export"), {"weekday": 2})
        self.assertEqual(len(list(csv.reader(StringIO(response.content.decode())))), 1)


class ConcurrentScheduleTests(TransactionTestCase):
    def test_simultaneous_entry_requests_cannot_double_book(self):
        create_schedule_fixture(self)
        self.original.delete()
        ready = Barrier(2)

        def request_slot():
            try:
                client = Client()
                client.force_login(self.admin)
                ready.wait(timeout=10)
                response = client.post(reverse("entry-create", args=[self.timetable.pk]), {
                    "weekday": 1, "time_slot": self.slot.pk, "subject": self.subject.pk,
                    "teacher": self.teacher.pk, "classroom": self.room.pk,
                })
                return response.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(request_slot)
            second = executor.submit(request_slot)
            self.assertCountEqual([first.result(timeout=20), second.result(timeout=20)], [302, 200])
        self.assertEqual(self.timetable.entries.count(), 1)


class StaffSchedulingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        create_schedule_fixture(cls)

    def test_teacher_can_create_draft_slot_and_own_lesson(self):
        self.other_timetable.delete()
        self.client.force_login(self.teacher_user)
        response = self.client.post(reverse("staff-timetable-create"), {"class_section": self.other_section.pk})
        timetable = Timetable.objects.get(class_section=self.other_section)
        self.assertRedirects(response, reverse("staff-timetable", args=[timetable.pk]))
        self.assertEqual(timetable.status, Timetable.Status.DRAFT)
        self.assertRedirects(self.client.post(reverse("staff-slot-create"), {
            "starts_at": "13:00", "ends_at": "14:00",
        }), reverse("staff-schedule"))
        slot = TimeSlot.objects.get(starts_at=time(13))
        data = {
            "weekday": 1, "time_slot": slot.pk, "subject": self.subject.pk,
            "classroom": self.room.pk, "teacher": self.other_teacher.pk,
        }
        create = reverse("staff-entry-create", args=[timetable.pk])
        self.assertRedirects(self.client.post(create, data), reverse("staff-timetable", args=[timetable.pk]))
        entry = timetable.entries.get()
        self.assertEqual(entry.teacher_id, self.teacher.pk)
        response = self.client.post(create, data)
        self.assertContains(response, "The class already has a lesson")
        self.assertEqual(timetable.entries.count(), 1)
        self.client.force_login(self.other_teacher_user)
        self.assertEqual(self.client.get(reverse("staff-entry-edit", args=[timetable.pk, entry.pk])).status_code, 404)
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("staff-timetable", args=[timetable.pk])).status_code, 403)

    def test_teacher_cannot_change_published_timetable(self):
        Timetable.objects.filter(pk=self.timetable.pk).update(status=Timetable.Status.PUBLISHED)
        self.client.force_login(self.teacher_user)
        self.assertEqual(self.client.get(reverse("staff-entry-create", args=[self.timetable.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("timetable-publish", args=[self.timetable.pk])).status_code, 403)
