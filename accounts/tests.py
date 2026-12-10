from django.test import Client, TestCase
from django.urls import reverse

from .models import User


class AuthenticationTests(TestCase):
    def test_login_and_logout(self):
        password = "Local-test-pass123!"
        User.objects.create_user("learner", password=password)
        self.assertRedirects(self.client.get(reverse("dashboard")), "/login/?next=/")
        self.assertEqual(self.client.post(reverse("login"), {
            "username": "learner", "password": "incorrect",
        }).status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertRedirects(self.client.post(reverse("login"), {
            "username": "learner", "password": password,
        }), reverse("dashboard"))
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("logout")), reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_mutation_requires_csrf(self):
        admin = User.objects.create_superuser("admin", password="Local-test-pass123!")
        client = Client(enforce_csrf_checks=True)
        client.force_login(admin)
        self.assertEqual(client.post(reverse("catalog-create", args=["departments"]), {
            "code": "EDU", "name": "Education",
        }).status_code, 403)

    def test_teacher_can_edit_only_own_contact_details(self):
        teacher = User.objects.create_user("teacher", role=User.Role.TEACHER)
        another = User.objects.create_user("another", role=User.Role.TEACHER)
        route = reverse("teacher-details")
        self.client.force_login(teacher)
        self.assertEqual(self.client.get(route).status_code, 200)
        self.assertRedirects(self.client.post(route, {
            "first_name": "Avery", "email": "avery@example.test",
            "role": User.Role.ADMIN, "id": another.pk,
        }), route)
        teacher.refresh_from_db()
        another.refresh_from_db()
        self.assertEqual(teacher.email, "avery@example.test")
        self.assertEqual(teacher.role, User.Role.TEACHER)
        self.assertEqual(another.email, "")
        self.client.force_login(User.objects.create_user("student"))
        self.assertEqual(self.client.get(route).status_code, 403)
