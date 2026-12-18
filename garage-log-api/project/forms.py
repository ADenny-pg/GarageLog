# File: forms.py
# Author: Alen Denny (adenny@bu.edu)
# Description: Forms for signing up, adding/editing cars, service records and
#   reminders, and for filtering the service history.

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Car, Owner, Reminder, ServiceRecord, ServiceType


class DateInput(forms.DateInput):
    """Shows the browser's date picker."""

    input_type = "date"


class SignupForm(UserCreationForm):
    """Creates a Django User and a linked Owner in one step."""

    first_name = forms.CharField(max_length=50)
    last_name = forms.CharField(max_length=50)
    email = forms.EmailField()

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email")

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            Owner.objects.create(
                user=user,
                first_name=self.cleaned_data["first_name"],
                last_name=self.cleaned_data["last_name"],
                email=self.cleaned_data["email"],
            )
        return user


class CarForm(forms.ModelForm):
    class Meta:
        model = Car
        fields = ["make", "model", "year", "nickname", "current_mileage", "image"]


class MileageForm(forms.ModelForm):
    """Quick form for updating only a car's odometer reading."""

    class Meta:
        model = Car
        fields = ["current_mileage"]
        labels = {"current_mileage": "Current mileage"}

    def clean_current_mileage(self):
        """An odometer can't go backwards."""
        new = self.cleaned_data["current_mileage"]
        old = self.initial.get("current_mileage") or 0
        if new < old:
            raise forms.ValidationError(f"Mileage can't be lower than the current {old} mi.")
        return new


class ServiceRecordForm(forms.ModelForm):
    class Meta:
        model = ServiceRecord
        fields = [
            "car",
            "service_type",
            "date",
            "mileage",
            "cost",
            "shop_name",
            "notes",
            "receipt_image",
        ]
        widgets = {"date": DateInput(), "notes": forms.Textarea(attrs={"rows": 3})}


class ReminderForm(forms.ModelForm):
    class Meta:
        model = Reminder
        fields = ["car", "service_type", "interval_miles", "interval_months", "is_active"]

    def clean(self):
        """A reminder needs a mileage interval, a time interval, or both."""
        cleaned = super().clean()
        if not cleaned.get("interval_miles") and not cleaned.get("interval_months"):
            raise forms.ValidationError("Set a mileage interval, a time interval, or both.")
        return cleaned


class ServiceRecordFilterForm(forms.Form):
    """GET-based search/filter form for the service history page."""

    q = forms.CharField(required=False, label="Search shop or notes")
    car = forms.ModelChoiceField(queryset=Car.objects.none(), required=False)
    service_type = forms.ModelChoiceField(queryset=ServiceType.objects.all(), required=False)
    date_from = forms.DateField(required=False, widget=DateInput())
    date_to = forms.DateField(required=False, widget=DateInput())
    min_cost = forms.DecimalField(required=False, min_value=0, decimal_places=2)
    max_cost = forms.DecimalField(required=False, min_value=0, decimal_places=2)

    def __init__(self, *args, owner=None, **kwargs):
        super().__init__(*args, **kwargs)
        if owner is not None:
            # only offer the logged-in owner's cars
            self.fields["car"].queryset = Car.objects.filter(owner=owner)
