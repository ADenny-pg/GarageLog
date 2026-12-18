# File: urls.py
# Author: Alen Denny (adenny@bu.edu)
# Description: URL patterns for the Garage Log app.

from django.contrib.auth import views as auth_views
from django.urls import include, path

from . import views

urlpatterns = [
    # Dashboard and accounts
    path("", views.DashboardView.as_view(), name="dashboard"),
    path("signup/", views.signup, name="project_signup"),
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="project/form.html",
            extra_context={"title": "Log in", "submit_label": "Log in"},
            next_page="dashboard",  # where to go after logging in
            redirect_authenticated_user=True,
        ),
        name="project_login",
    ),
    path("logout/", auth_views.LogoutView.as_view(next_page="project_login"), name="project_logout"),
    # Cars
    path("cars/", views.ShowAllCarsView.as_view(), name="show_all_cars"),
    path("car/create/", views.CreateCarView.as_view(), name="create_car"),
    path("car/<int:pk>/", views.ShowCarView.as_view(), name="show_car"),
    path("car/<int:pk>/update/", views.UpdateCarView.as_view(), name="update_car"),
    path("car/<int:pk>/delete/", views.DeleteCarView.as_view(), name="delete_car"),
    path("car/<int:pk>/mileage/", views.UpdateMileageView.as_view(), name="update_mileage"),
    # Service records
    path("records/", views.ShowAllRecordsView.as_view(), name="show_all_records"),
    path("record/create/", views.CreateRecordView.as_view(), name="create_record"),
    path("record/<int:pk>/", views.ShowRecordView.as_view(), name="show_record"),
    path("record/<int:pk>/update/", views.UpdateRecordView.as_view(), name="update_record"),
    path("record/<int:pk>/delete/", views.DeleteRecordView.as_view(), name="delete_record"),
    # Reminders
    path("reminder/create/", views.CreateReminderView.as_view(), name="create_reminder"),
    path("reminder/<int:pk>/update/", views.UpdateReminderView.as_view(), name="update_reminder"),
    path("reminder/<int:pk>/delete/", views.DeleteReminderView.as_view(), name="delete_reminder"),
    # REST API (used by the React front end)
    path("api/", include("project.api_urls")),
    # Reports
    path("report/", views.ReportView.as_view(), name="report"),
]
