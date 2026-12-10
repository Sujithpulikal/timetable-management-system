from django.contrib.auth import views as auth_views
from django.urls import include, path

from accounts.forms import AdministratorLoginForm, StaffLoginForm, StudentLoginForm
from accounts.views import teacher_details
from dashboard.views import dashboard, home

urlpatterns = [
    path("", home, name="home"),
    path("dashboard/", dashboard, name="dashboard"),
    path("login/admin/", auth_views.LoginView.as_view(
        authentication_form=AdministratorLoginForm, extra_context={"portal": "Administrator"},
    ), name="admin-login"),
    path("login/staff/", auth_views.LoginView.as_view(
        authentication_form=StaffLoginForm, extra_context={"portal": "Staff"},
    ), name="staff-login"),
    path("login/student/", auth_views.LoginView.as_view(
        authentication_form=StudentLoginForm, extra_context={"portal": "Student"},
    ), name="student-login"),
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("password/", auth_views.PasswordChangeView.as_view(success_url="/dashboard/"), name="password-change"),
    path("profile/", teacher_details, name="teacher-details"),
    path("catalog/", include("academics.urls")),
    path("schedule/", include("scheduling.urls")),
]
