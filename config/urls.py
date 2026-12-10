from django.contrib.auth import views as auth_views
from django.urls import include, path

from accounts.views import teacher_details
from dashboard.views import dashboard

urlpatterns = [
    path("", dashboard, name="dashboard"),
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("password/", auth_views.PasswordChangeView.as_view(success_url="/"), name="password-change"),
    path("profile/", teacher_details, name="teacher-details"),
    path("catalog/", include("academics.urls")),
    path("schedule/", include("scheduling.urls")),
]
