from django.contrib.auth.models import AbstractUser, UserManager
from django.core.exceptions import ValidationError
from django.db import models


class AccountManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields["role"] = User.Role.ADMIN
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administrator"
        TEACHER = "TEACHER", "Teacher"
        STUDENT = "STUDENT", "Student"

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)
    objects = AccountManager()


class TeacherProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="teacher_profile")
    department = models.ForeignKey("academics.Department", on_delete=models.PROTECT)
    employee_id = models.CharField(max_length=30, unique=True)

    def clean(self):
        if self.user_id and self.user.role != User.Role.TEACHER:
            raise ValidationError({"user": "Select a teacher account."})

    def __str__(self):
        return self.user.get_full_name() or self.user.username


class StudentProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="student_profile")
    class_section = models.ForeignKey("academics.ClassSection", on_delete=models.PROTECT)
    roll_number = models.CharField(max_length=30, unique=True)

    def clean(self):
        if self.user_id and self.user.role != User.Role.STUDENT:
            raise ValidationError({"user": "Select a student account."})

    def __str__(self):
        return self.user.get_full_name() or self.user.username
