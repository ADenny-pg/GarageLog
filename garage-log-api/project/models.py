# File: models.py
# Author: Alen Denny (adenny@bu.edu)
# Description: Data models for Garage Log, a car maintenance tracker.
#   ServiceType and Owner can stand on their own. Car, ServiceRecord and
#   Reminder are connected to them with foreign keys:
#     Owner -> Car -> ServiceRecord / Reminder, and ServiceType -> ServiceRecord / Reminder.

from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse


class ServiceType(models.Model):
    """A kind of maintenance (oil change, brake pads, ...). Stands alone: no foreign keys."""

    CATEGORY_CHOICES = [
        ("engine", "Engine"),
        ("brakes", "Brakes"),
        ("tires", "Tires"),
        ("fluids", "Fluids"),
        ("other", "Other"),
    ]

    name = models.CharField(max_length=100, unique=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default="other")
    default_interval_miles = models.PositiveIntegerField(null=True, blank=True)
    default_interval_months = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["category", "name"]

    def __str__(self):
        return self.name


class Owner(models.Model):
    """A person who owns cars. Linked one-to-one to Django's User so they can log in."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50)
    email = models.EmailField()

    class Meta:
        ordering = ["last_name", "first_name"]

    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class Car(models.Model):
    """A car in an owner's garage. Requires an Owner (foreign key)."""

    owner = models.ForeignKey(Owner, on_delete=models.CASCADE, related_name="cars")
    make = models.CharField(max_length=50)
    model = models.CharField(max_length=50)
    year = models.PositiveSmallIntegerField(validators=[MinValueValidator(1900)])
    nickname = models.CharField(max_length=50, blank=True)
    current_mileage = models.PositiveIntegerField(default=0)
    image = models.ImageField(upload_to="cars/", null=True, blank=True)

    class Meta:
        ordering = ["owner", "-year"]

    def get_absolute_url(self):
        """Page that shows this car."""
        return reverse("show_car", kwargs={"pk": self.pk})

    def __str__(self):
        label = f"{self.year} {self.make} {self.model}"
        return f"{label} ({self.nickname})" if self.nickname else label


class ServiceRecord(models.Model):
    """One completed service on one car. Requires a Car and a ServiceType (two foreign keys)."""

    car = models.ForeignKey(Car, on_delete=models.CASCADE, related_name="service_records")
    # PROTECT: a service type that has history cannot be deleted by accident
    service_type = models.ForeignKey(
        ServiceType, on_delete=models.PROTECT, related_name="service_records"
    )
    date = models.DateField()
    mileage = models.PositiveIntegerField()
    cost = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(0)])
    shop_name = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    receipt_image = models.ImageField(upload_to="receipts/", null=True, blank=True)

    class Meta:
        ordering = ["-date"]

    def get_absolute_url(self):
        """Page that shows this service record."""
        return reverse("show_record", kwargs={"pk": self.pk})

    def __str__(self):
        return f"{self.service_type} on {self.car} ({self.date})"


class Reminder(models.Model):
    """A recurring maintenance rule for one car. Requires a Car and a ServiceType."""

    car = models.ForeignKey(Car, on_delete=models.CASCADE, related_name="reminders")
    service_type = models.ForeignKey(
        ServiceType, on_delete=models.CASCADE, related_name="reminders"
    )
    interval_miles = models.PositiveIntegerField(null=True, blank=True)
    interval_months = models.PositiveIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.service_type} reminder for {self.car}"
