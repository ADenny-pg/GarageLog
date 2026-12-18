# File: api_views.py
# Author: Alen Denny (adenny@bu.edu)
# Description: REST API views for Garage Log (Django REST Framework, token login).
#   Every endpoint only returns or changes the logged-in owner's own data.

from django.db.models import Max, Min, Q, Sum
from django.db.models.functions import TruncMonth
from rest_framework import viewsets
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.serializers import AuthTokenSerializer
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .forms import ServiceRecordFilterForm
from .models import Car, Owner, Reminder, ServiceRecord, ServiceType
from .serializers import (
    CarDetailSerializer,
    CarSerializer,
    MileageSerializer,
    OwnerSerializer,
    ReminderSerializer,
    ServiceRecordSerializer,
    ServiceTypeSerializer,
    SignupSerializer,
)
from .views import STATUS_ORDER


# ---------------------------------------------------------------- helpers
def get_owner(user):
    """Find (or create) the Owner for a logged-in user."""
    owner, _ = Owner.objects.get_or_create(
        user=user,
        defaults={
            "first_name": user.first_name or user.username,
            "last_name": user.last_name,
            "email": user.email,
        },
    )
    return owner


def auth_payload(user):
    """What the front end gets after signing up or logging in."""
    token, _ = Token.objects.get_or_create(user=user)
    return {
        "token": token.key,
        "user": {"id": user.id, "username": user.username},
        "owner": OwnerSerializer(get_owner(user)).data,
    }


class GarageAPIMixin:
    """Shared settings: token login required, JSON or multipart (for photos) bodies.
    Set here (not globally) so other apps in the project are not affected."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    pagination_class = None

    def get_owner(self):
        if not hasattr(self, "_owner"):
            self._owner = get_owner(self.request.user)
        return self._owner


class RecordPagination(PageNumberPagination):
    """10 per page, plus the total cost of everything that matches the filters."""

    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100

    def paginate_queryset(self, queryset, request, view=None):
        self.total_cost = float(queryset.aggregate(total=Sum("cost"))["total"] or 0)
        return super().paginate_queryset(queryset, request, view)

    def get_paginated_response(self, data):
        response = super().get_paginated_response(data)
        response.data["total_cost"] = self.total_cost
        return response


# ------------------------------------------------------------------- auth
class SignupAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(auth_payload(user), status=201)


class LoginAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = AuthTokenSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        return Response(auth_payload(serializer.validated_data["user"]))


class LogoutAPIView(GarageAPIMixin, APIView):
    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=204)


class MeAPIView(GarageAPIMixin, APIView):
    def get(self, request):
        user = request.user
        return Response(
            {
                "user": {"id": user.id, "username": user.username},
                "owner": OwnerSerializer(get_owner(user)).data,
            }
        )


# ---------------------------------------------------------------- viewsets
class ServiceTypeViewSet(GarageAPIMixin, viewsets.ReadOnlyModelViewSet):
    queryset = ServiceType.objects.all()
    serializer_class = ServiceTypeSerializer


class CarViewSet(GarageAPIMixin, viewsets.ModelViewSet):
    def get_queryset(self):
        return Car.objects.filter(owner=self.get_owner())

    def get_serializer_class(self):
        return CarDetailSerializer if self.action == "retrieve" else CarSerializer

    def perform_create(self, serializer):
        serializer.save(owner=self.get_owner())

    @action(detail=True, methods=["post"])
    def mileage(self, request, pk=None):
        """POST {"current_mileage": 12345} to update a car's odometer."""
        car = self.get_object()
        serializer = MileageSerializer(data=request.data, context={"car": car})
        serializer.is_valid(raise_exception=True)
        car.current_mileage = serializer.validated_data["current_mileage"]
        car.save(update_fields=["current_mileage"])
        return Response(CarSerializer(car, context={"request": request}).data)


class ServiceRecordViewSet(GarageAPIMixin, viewsets.ModelViewSet):
    serializer_class = ServiceRecordSerializer
    pagination_class = RecordPagination

    def get_queryset(self):
        owner = self.get_owner()
        qs = ServiceRecord.objects.filter(car__owner=owner).select_related("car", "service_type")
        if self.action != "list":
            return qs

        # search/filter: ?q=&car=&service_type=&date_from=&date_to=&min_cost=&max_cost=
        form = ServiceRecordFilterForm(self.request.query_params, owner=owner)
        if not form.is_valid():
            raise ValidationError({k: [str(e) for e in v] for k, v in form.errors.items()})
        data = form.cleaned_data
        if data["q"]:
            qs = qs.filter(Q(shop_name__icontains=data["q"]) | Q(notes__icontains=data["q"]))
        if data["car"]:
            qs = qs.filter(car=data["car"])
        if data["service_type"]:
            qs = qs.filter(service_type=data["service_type"])
        if data["date_from"]:
            qs = qs.filter(date__gte=data["date_from"])
        if data["date_to"]:
            qs = qs.filter(date__lte=data["date_to"])
        if data["min_cost"] is not None:
            qs = qs.filter(cost__gte=data["min_cost"])
        if data["max_cost"] is not None:
            qs = qs.filter(cost__lte=data["max_cost"])
        return qs


class ReminderViewSet(GarageAPIMixin, viewsets.ModelViewSet):
    serializer_class = ReminderSerializer

    def get_queryset(self):
        qs = Reminder.objects.filter(car__owner=self.get_owner()).select_related(
            "car", "service_type"
        )
        car_id = self.request.query_params.get("car", "")
        if car_id.isdigit():
            qs = qs.filter(car_id=int(car_id))
        return qs


# ---------------------------------------------------------- dashboard/report
class DashboardAPIView(GarageAPIMixin, APIView):
    """Everything the home page needs in one request."""

    def get(self, request):
        context = {"request": request}
        cars = Car.objects.filter(owner=get_owner(request.user))
        records = ServiceRecord.objects.filter(car__in=cars)
        reminders = Reminder.objects.filter(car__in=cars, is_active=True).select_related(
            "car", "service_type"
        )
        reminder_data = sorted(
            ReminderSerializer(reminders, many=True, context=context).data,
            key=lambda r: STATUS_ORDER[r["status_info"]["status"]],
        )
        recent = records.select_related("car", "service_type")[:5]
        return Response(
            {
                "stats": {
                    "cars": cars.count(),
                    "records": records.count(),
                    "spent": float(records.aggregate(total=Sum("cost"))["total"] or 0),
                    "overdue": sum(
                        1 for r in reminder_data if r["status_info"]["status"] == "overdue"
                    ),
                },
                "reminders": reminder_data,
                "cars": CarSerializer(cars, many=True, context=context).data,
                "recent_records": ServiceRecordSerializer(recent, many=True, context=context).data,
            }
        )


class ReportAPIView(GarageAPIMixin, APIView):
    """Numbers for the charts: spend by category, by month, and cost per mile per car."""

    def get(self, request):
        owner = get_owner(request.user)
        records = ServiceRecord.objects.filter(car__owner=owner)
        category_names = dict(ServiceType.CATEGORY_CHOICES)

        by_category = [
            {
                "category": row["service_type__category"],
                "label": category_names[row["service_type__category"]],
                "total": float(row["total"]),
            }
            for row in records.values("service_type__category")
            .annotate(total=Sum("cost"))
            .order_by("-total")
        ]
        by_month = [
            {
                "month": row["month"].strftime("%Y-%m"),
                "label": row["month"].strftime("%b %Y"),
                "total": float(row["total"]),
            }
            for row in records.annotate(month=TruncMonth("date"))
            .values("month")
            .annotate(total=Sum("cost"))
            .order_by("month")
        ]

        per_car = []
        for car in Car.objects.filter(owner=owner):
            car_records = car.service_records.all()
            total = float(car_records.aggregate(total=Sum("cost"))["total"] or 0)
            span = car_records.aggregate(lo=Min("mileage"), hi=Max("mileage"))
            miles = (span["hi"] - span["lo"]) if span["hi"] is not None else 0
            per_car.append(
                {
                    "car_id": car.id,
                    "car_name": str(car),
                    "total": total,
                    "miles": miles,
                    "cost_per_mile": round(total / miles, 3) if miles > 0 else None,
                }
            )
        return Response(
            {
                "has_data": records.exists(),
                "by_category": by_category,
                "by_month": by_month,
                "per_car": per_car,
            }
        )
