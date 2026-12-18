# File: api_urls.py
# Author: Alen Denny (adenny@bu.edu)
# Description: URL patterns for the Garage Log REST API (included under api/).

from django.urls import path
from rest_framework.routers import SimpleRouter

from . import api_views

router = SimpleRouter()
router.register("cars", api_views.CarViewSet, basename="api-car")
router.register("records", api_views.ServiceRecordViewSet, basename="api-record")
router.register("reminders", api_views.ReminderViewSet, basename="api-reminder")
router.register("service-types", api_views.ServiceTypeViewSet, basename="api-service-type")

urlpatterns = [
    path("signup/", api_views.SignupAPIView.as_view(), name="api-signup"),
    path("login/", api_views.LoginAPIView.as_view(), name="api-login"),
    path("logout/", api_views.LogoutAPIView.as_view(), name="api-logout"),
    path("me/", api_views.MeAPIView.as_view(), name="api-me"),
    path("dashboard/", api_views.DashboardAPIView.as_view(), name="api-dashboard"),
    path("report/", api_views.ReportAPIView.as_view(), name="api-report"),
] + router.urls
