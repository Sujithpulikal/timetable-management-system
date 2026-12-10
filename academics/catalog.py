from dataclasses import dataclass

from accounts.models import StudentProfile, TeacherProfile, User

from .models import AcademicYear, Classroom, ClassSection, Department, Semester, Subject, TeachingAssignment, TimeSlot


@dataclass(frozen=True)
class Resource:
    title: str
    model: type
    fields: tuple[str, ...]


CATALOG = {
    "departments": Resource("Departments", Department, ("code", "name")),
    "years": Resource("Academic years", AcademicYear, ("name", "starts_on", "ends_on")),
    "semesters": Resource("Semesters", Semester, ("academic_year", "name")),
    "classes": Resource("Class sections", ClassSection, ("department", "semester", "name")),
    "subjects": Resource("Subjects", Subject, ("department", "semester", "code", "name")),
    "rooms": Resource("Classrooms", Classroom, ("name",)),
    "slots": Resource("Time slots", TimeSlot, ("starts_at", "ends_at")),
    "accounts": Resource("User accounts", User, ()),
    "teachers": Resource("Teacher profiles", TeacherProfile, ("user", "department", "employee_id")),
    "students": Resource("Student profiles", StudentProfile, ("user", "class_section", "roll_number")),
    "assignments": Resource("Teaching assignments", TeachingAssignment, ("teacher", "subject", "class_section")),
}
