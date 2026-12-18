# File: serializers.py
# Author: Alen Denny (adenny@bu.edu)
# Description: Django REST Framework serializers for the Garage Log API. They turn
#   models into JSON for the React front end and validate the data it sends back.

from django.contrib.auth import password_validation
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Sum
from rest_framework import serializers

from .models import Car, Owner, Reminder, ServiceRecord, ServiceType
from .views import STATUS_ORDER, reminder_status


class OwnedCarField(serializers.PrimaryKeyRelatedField):
    """A car id that must belong to the logged-in user (so nobody can use someone else's car)."""

    def get_queryset(self):
        request = self.context.get("request")
        if request is None or not request.user.is_authenticated:
            return Car.objects.none()
        return Car.objects.filter(owner__user=request.user)


class OwnerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Owner
        fields = ["id", "first_name", "last_name", "email"]


class ServiceTypeSerializer(serializers.ModelSerializer):
    category_label = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = ServiceType
        fields = [
            "id",
            "name",
            "category",
            "category_label",
            "default_interval_miles",
            "default_interval_months",
        ]


class CarSerializer(serializers.ModelSerializer):
    display_name = serializers.SerializerMethodField()

    class Meta:
        model = Car
        fields = [
            "id",
            "make",
            "model",
            "year",
            "nickname",
            "current_mileage",
            "image",
            "display_name",
        ]

    def get_display_name(self, obj):
        return str(obj)


class ServiceRecordSerializer(serializers.ModelSerializer):
    car = OwnedCarField()
    car_name = serializers.CharField(source="car", read_only=True)
    service_type_name = serializers.CharField(source="service_type.name", read_only=True)
    cost = serializers.DecimalField(
        max_digits=8, decimal_places=2, min_value=0, coerce_to_string=False
    )

    class Meta:
        model = ServiceRecord
        fields = [
            "id",
            "car",
            "car_name",
            "service_type",
            "service_type_name",
            "date",
            "mileage",
            "cost",
            "shop_name",
            "notes",
            "receipt_image",
        ]

    def create(self, validated_data):
        record = super().create(validated_data)
        # a newer odometer reading on the record updates the car (same as the web app)
        car = record.car
        if record.mileage > car.current_mileage:
            car.current_mileage = record.mileage
            car.save(update_fields=["current_mileage"])
        return record


class ReminderSerializer(serializers.ModelSerializer):
    car = OwnedCarField()
    car_name = serializers.CharField(source="car", read_only=True)
    service_type_name = serializers.CharField(source="service_type.name", read_only=True)
    status_info = serializers.SerializerMethodField()

    class Meta:
        model = Reminder
        fields = [
            "id",
            "car",
            "car_name",
            "service_type",
            "service_type_name",
            "interval_miles",
            "interval_months",
            "is_active",
            "status_info",
        ]

    def get_status_info(self, obj):
        """Overdue / due soon / OK, worked out from the last matching service."""
        info = reminder_status(obj)
        last = info["last"]
        return {
            "status": info["status"],
            "label": info["label"],
            "due_miles": info["due_miles"],
            "due_date": info["due_date"],
            "last_date": last.date if last else None,
            "last_mileage": last.mileage if last else None,
        }

    def validate(self, attrs):
        """A reminder needs a mileage interval, a time interval, or both."""
        miles = attrs.get("interval_miles", getattr(self.instance, "interval_miles", None))
        months = attrs.get("interval_months", getattr(self.instance, "interval_months", None))
        if not miles and not months:
            raise serializers.ValidationError(
                "Set a mileage interval, a time interval, or both."
            )
        return attrs


class CarDetailSerializer(CarSerializer):
    """One car plus its total spend, reminders (most urgent first) and recent services."""

    total_spent = serializers.SerializerMethodField()
    reminders = serializers.SerializerMethodField()
    recent_records = serializers.SerializerMethodField()

    class Meta(CarSerializer.Meta):
        fields = CarSerializer.Meta.fields + ["total_spent", "reminders", "recent_records"]

    def get_total_spent(self, obj):
        total = obj.service_records.aggregate(total=Sum("cost"))["total"] or 0
        return float(total)

    def get_reminders(self, obj):
        reminders = obj.reminders.select_related("car", "service_type")
        data = ReminderSerializer(reminders, many=True, context=self.context).data
        return sorted(data, key=lambda r: STATUS_ORDER[r["status_info"]["status"]])

    def get_recent_records(self, obj):
        records = obj.service_records.select_related("car", "service_type")[:10]
        return ServiceRecordSerializer(records, many=True, context=self.context).data


class MileageSerializer(serializers.Serializer):
    """Just the new odometer reading; the car comes in through the context."""

    current_mileage = serializers.IntegerField(min_value=0)

    def validate_current_mileage(self, value):
        old = self.context["car"].current_mileage
        if value < old:
            raise serializers.ValidationError(f"Mileage can't be lower than the current {old} mi.")
        return value


class SignupSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    first_name = serializers.CharField(max_length=50)
    last_name = serializers.CharField(max_length=50)
    email = serializers.EmailField()

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("A user with that username already exists.")
        return value

    def validate(self, attrs):
        # run Django's password rules (length, common passwords, ...)
        user = User(
            username=attrs["username"],
            first_name=attrs["first_name"],
            last_name=attrs["last_name"],
            email=attrs["email"],
        )
        password_validation.validate_password(attrs["password"], user)
        return attrs

    def create(self, validated_data):
        """Create the User and its Owner together."""
        with transaction.atomic():
            user = User.objects.create_user(
                username=validated_data["username"],
                password=validated_data["password"],
                email=validated_data["email"],
                first_name=validated_data["first_name"],
                last_name=validated_data["last_name"],
            )
            Owner.objects.create(
                user=user,
                first_name=validated_data["first_name"],
                last_name=validated_data["last_name"],
                email=validated_data["email"],
            )
        return user
