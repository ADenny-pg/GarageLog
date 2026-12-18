# File: admin.py
# Author: Alen Denny (adenny@bu.edu)
# Description: Registers the Garage Log models with the Django admin site.

from django.contrib import admin

from .models import Car, Owner, Reminder, ServiceRecord, ServiceType


@admin.register(ServiceType)
class ServiceTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "default_interval_miles", "default_interval_months")
    list_filter = ("category",)
    search_fields = ("name",)


@admin.register(Owner)
class OwnerAdmin(admin.ModelAdmin):
    list_display = ("first_name", "last_name", "email", "user")
    search_fields = ("first_name", "last_name", "email")


@admin.register(Car)
class CarAdmin(admin.ModelAdmin):
    list_display = ("year", "make", "model", "nickname", "owner", "current_mileage")
    list_filter = ("make", "owner")
    search_fields = ("make", "model", "nickname")


@admin.register(ServiceRecord)
class ServiceRecordAdmin(admin.ModelAdmin):
    list_display = ("date", "car", "service_type", "mileage", "cost", "shop_name")
    list_filter = ("service_type", "car")
    search_fields = ("shop_name", "notes")


@admin.register(Reminder)
class ReminderAdmin(admin.ModelAdmin):
    list_display = ("car", "service_type", "interval_miles", "interval_months", "is_active")
    list_filter = ("is_active", "service_type")
