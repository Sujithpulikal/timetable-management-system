from django.test import TestCase
from django.urls import reverse

from accounts.models import User

from .models import Department


class CatalogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser("admin", password="Local-test-pass123!")
        cls.student = User.objects.create_user("student", password="Local-test-pass123!")

    def test_catalog_crud(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("catalog")).status_code, 200)
        create = reverse("catalog-create", args=["departments"])
        self.assertEqual(self.client.get(create).status_code, 200)
        self.assertFalse(Department.objects.exists())
        self.assertRedirects(
            self.client.post(create, {"code": "EDU", "name": "Education"}),
            reverse("catalog-list", args=["departments"]),
        )
        record = Department.objects.get()
        edit = reverse("catalog-edit", args=["departments", record.pk])
        self.assertEqual(self.client.post(edit, {"code": "EDU", "name": "Teacher Education"}).status_code, 302)
        record.refresh_from_db()
        self.assertEqual(record.name, "Teacher Education")
        delete = reverse("catalog-delete", args=["departments", record.pk])
        self.assertEqual(self.client.get(delete).status_code, 200)
        self.assertTrue(Department.objects.filter(pk=record.pk).exists())
        self.assertEqual(self.client.post(delete).status_code, 302)
        self.assertFalse(Department.objects.exists())

    def test_account_creation_hashes_password(self):
        self.client.force_login(self.admin)
        password = "New-teaching-pass123!"
        response = self.client.post(reverse("catalog-create", args=["accounts"]), {
            "username": "new_teacher", "role": User.Role.TEACHER,
            "password1": password, "password2": password,
        })
        self.assertRedirects(response, reverse("catalog-list", args=["accounts"]))
        self.assertTrue(User.objects.get(username="new_teacher").check_password(password))

    def test_student_cannot_access_catalog(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("catalog")).status_code, 403)
        self.assertEqual(self.client.post(reverse("catalog-create", args=["departments"]), {
            "code": "EDU", "name": "Education",
        }).status_code, 403)
        self.assertFalse(Department.objects.exists())
