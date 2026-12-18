# File: views.py
# Author: Alen Denny (adenny@bu.edu)
# Description: Views for Garage Log. Generic class-based views handle the list,
#   detail, create, update and delete pages. signup is a function-based view
#   because it creates a User and an Owner together. Every view only shows the
#   logged-in owner's own data.

import calendar
from datetime import date

import plotly.graph_objects as go
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Max, Min, Q, Sum
from django.db.models.functions import TruncMonth
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)
from plotly.offline import plot

from .forms import (
    CarForm,
    MileageForm,
    ReminderForm,
    ServiceRecordFilterForm,
    ServiceRecordForm,
    SignupForm,
)
from .models import Car, Owner, Reminder, ServiceRecord, ServiceType

SOON_MILES = 500  # "due soon" when this close to the due mileage
SOON_DAYS = 30  # ...or this close to the due date
CHART_COLOR = "#ea580c"  # matches the site accent color
STATUS_ORDER = {"overdue": 0, "soon": 1, "no_history": 2, "ok": 3}
STATUS_LABELS = {
    "overdue": "Overdue",
    "soon": "Due soon",
    "no_history": "No history",
    "ok": "OK",
}


# ---------------------------------------------------------------- helpers
def add_months(d, months):
    """Return date d moved forward by a number of months."""
    index = d.month - 1 + months
    year = d.year + index // 12
    month = index % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def reminder_status(reminder):
    """Work out when a reminder is next due, based on the last matching service."""
    last = (
        ServiceRecord.objects.filter(car=reminder.car, service_type=reminder.service_type)
        .order_by("-date", "-mileage")
        .first()
    )
    info = {
        "reminder": reminder,
        "last": last,
        "due_miles": None,
        "due_date": None,
        "status": "no_history",
    }
    if last is not None:
        today = date.today()
        mileage = reminder.car.current_mileage
        if reminder.interval_miles:
            info["due_miles"] = last.mileage + reminder.interval_miles
        if reminder.interval_months:
            info["due_date"] = add_months(last.date, reminder.interval_months)

        due_miles, due_date = info["due_miles"], info["due_date"]
        overdue = (due_miles is not None and mileage >= due_miles) or (
            due_date is not None and today >= due_date
        )
        soon = (due_miles is not None and mileage >= due_miles - SOON_MILES) or (
            due_date is not None and (due_date - today).days <= SOON_DAYS
        )
        info["status"] = "overdue" if overdue else "soon" if soon else "ok"
    info["label"] = STATUS_LABELS[info["status"]]
    return info


def sorted_statuses(reminders):
    """Reminder statuses with the most urgent first."""
    statuses = [reminder_status(r) for r in reminders]
    return sorted(statuses, key=lambda s: STATUS_ORDER[s["status"]])


def make_chart(fig, first=False):
    """Plotly figure as an HTML div; only the first chart on a page loads plotly.js."""
    return plot(fig, output_type="div", include_plotlyjs="cdn" if first else False)


# ----------------------------------------------------------------- mixins
class OwnerMixin(LoginRequiredMixin):
    """Requires login and finds (or creates) the Owner for the logged-in user."""

    login_url = reverse_lazy("project_login")  # where logged-out visitors are sent

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.owner, _ = Owner.objects.get_or_create(
                user=request.user,
                defaults={
                    "first_name": request.user.first_name or request.user.username,
                    "last_name": request.user.last_name,
                    "email": request.user.email,
                },
            )
        return super().dispatch(request, *args, **kwargs)


class CarChoiceMixin:
    """Limit the 'car' dropdown to the logged-in owner's cars."""

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["car"].queryset = Car.objects.filter(owner=self.owner)
        return form


class CarPrefillMixin:
    """Allow ?car=<pk> in the URL to preselect a car on create forms."""

    def get_initial(self):
        initial = super().get_initial()
        car_id = self.request.GET.get("car", "")
        if car_id.isdigit():
            initial["car"] = int(car_id)
        return initial


# ------------------------------------------------------------------- auth
def signup(request):
    """Function-based view: generic views don't fit creating a User and Owner together."""
    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("dashboard")
    else:
        form = SignupForm()
    context = {"form": form, "title": "Sign up", "submit_label": "Create account"}
    return render(request, "project/form.html", context)


# -------------------------------------------------------------- dashboard
class DashboardView(OwnerMixin, TemplateView):
    """Home page: what is overdue or due soon, plus quick links."""

    template_name = "project/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cars = Car.objects.filter(owner=self.owner)
        reminders = Reminder.objects.filter(car__in=cars, is_active=True).select_related(
            "car", "service_type"
        )
        all_records = ServiceRecord.objects.filter(car__in=cars)
        statuses = sorted_statuses(reminders)
        ctx["cars"] = cars
        ctx["reminders"] = statuses
        ctx["recent_records"] = all_records.select_related("car", "service_type")[:5]
        # numbers for the stat tiles at the top of the dashboard
        ctx["stats"] = {
            "cars": cars.count(),
            "records": all_records.count(),
            "spent": all_records.aggregate(total=Sum("cost"))["total"] or 0,
            "overdue": sum(1 for s in statuses if s["status"] == "overdue"),
        }
        return ctx


# ------------------------------------------------------------------- cars
class ShowAllCarsView(OwnerMixin, ListView):
    model = Car
    template_name = "project/show_all_cars.html"
    context_object_name = "cars"

    def get_queryset(self):
        return Car.objects.filter(owner=self.owner)


class ShowCarView(OwnerMixin, DetailView):
    model = Car
    template_name = "project/show_car.html"
    context_object_name = "car"

    def get_queryset(self):
        return Car.objects.filter(owner=self.owner)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        records = self.object.service_records.select_related("service_type")
        ctx["records"] = records[:10]
        ctx["total_spent"] = records.aggregate(total=Sum("cost"))["total"] or 0
        ctx["reminders"] = sorted_statuses(self.object.reminders.select_related("service_type"))
        return ctx


class CreateCarView(OwnerMixin, CreateView):
    model = Car
    form_class = CarForm
    template_name = "project/form.html"
    extra_context = {"title": "Add a car", "submit_label": "Add car"}

    def form_valid(self, form):
        form.instance.owner = self.owner
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("show_car", kwargs={"pk": self.object.pk})


class UpdateCarView(OwnerMixin, UpdateView):
    model = Car
    form_class = CarForm
    template_name = "project/form.html"
    extra_context = {"title": "Edit car", "submit_label": "Save changes"}

    def get_queryset(self):
        return Car.objects.filter(owner=self.owner)

    def get_success_url(self):
        return reverse("show_car", kwargs={"pk": self.object.pk})


class UpdateMileageView(OwnerMixin, UpdateView):
    """Quick way to update a car's odometer without logging a service."""

    model = Car
    form_class = MileageForm
    template_name = "project/form.html"
    extra_context = {"title": "Update mileage", "submit_label": "Update mileage"}

    def get_queryset(self):
        return Car.objects.filter(owner=self.owner)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["title"] = f"Update mileage: {self.object}"
        ctx["cancel_url"] = reverse("show_car", kwargs={"pk": self.object.pk})
        return ctx

    def get_success_url(self):
        return reverse("show_car", kwargs={"pk": self.object.pk})


class DeleteCarView(OwnerMixin, DeleteView):
    model = Car
    template_name = "project/confirm_delete.html"
    extra_context = {"title": "Delete car"}
    success_url = reverse_lazy("show_all_cars")

    def get_queryset(self):
        return Car.objects.filter(owner=self.owner)


# --------------------------------------------------------- service records
class ShowAllRecordsView(OwnerMixin, ListView):
    """Service history with search and filtering through GET parameters."""

    model = ServiceRecord
    template_name = "project/show_all_records.html"
    context_object_name = "records"
    paginate_by = 10

    def get_queryset(self):
        qs = ServiceRecord.objects.filter(car__owner=self.owner).select_related(
            "car", "service_type"
        )
        self.filter_form = ServiceRecordFilterForm(self.request.GET or None, owner=self.owner)
        if self.filter_form.is_valid():
            data = self.filter_form.cleaned_data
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

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        params = self.request.GET.copy()
        params.pop("page", None)  # keep the filters, drop the old page number
        ctx["filter_form"] = self.filter_form
        ctx["querystring"] = params.urlencode()
        ctx["total_cost"] = self.object_list.aggregate(total=Sum("cost"))["total"] or 0
        return ctx


class ShowRecordView(OwnerMixin, DetailView):
    model = ServiceRecord
    template_name = "project/show_record.html"
    context_object_name = "record"

    def get_queryset(self):
        return ServiceRecord.objects.filter(car__owner=self.owner)


class CreateRecordView(OwnerMixin, CarChoiceMixin, CarPrefillMixin, CreateView):
    model = ServiceRecord
    form_class = ServiceRecordForm
    template_name = "project/form.html"
    extra_context = {"title": "Log a service", "submit_label": "Log service"}

    def form_valid(self, form):
        response = super().form_valid(form)
        # a newer odometer reading on the record updates the car
        car = self.object.car
        if self.object.mileage > car.current_mileage:
            car.current_mileage = self.object.mileage
            car.save(update_fields=["current_mileage"])
        return response

    def get_success_url(self):
        return reverse("show_car", kwargs={"pk": self.object.car_id})


class UpdateRecordView(OwnerMixin, CarChoiceMixin, UpdateView):
    model = ServiceRecord
    form_class = ServiceRecordForm
    template_name = "project/form.html"
    extra_context = {"title": "Edit service record", "submit_label": "Save changes"}

    def get_queryset(self):
        return ServiceRecord.objects.filter(car__owner=self.owner)

    def get_success_url(self):
        return reverse("show_record", kwargs={"pk": self.object.pk})


class DeleteRecordView(OwnerMixin, DeleteView):
    model = ServiceRecord
    template_name = "project/confirm_delete.html"
    extra_context = {"title": "Delete service record"}
    success_url = reverse_lazy("show_all_records")

    def get_queryset(self):
        return ServiceRecord.objects.filter(car__owner=self.owner)


# --------------------------------------------------------------- reminders
class CreateReminderView(OwnerMixin, CarChoiceMixin, CarPrefillMixin, CreateView):
    model = Reminder
    form_class = ReminderForm
    template_name = "project/form.html"
    extra_context = {"title": "Add a reminder", "submit_label": "Add reminder"}

    def get_success_url(self):
        return reverse("show_car", kwargs={"pk": self.object.car_id})


class UpdateReminderView(OwnerMixin, CarChoiceMixin, UpdateView):
    model = Reminder
    form_class = ReminderForm
    template_name = "project/form.html"
    extra_context = {"title": "Edit reminder", "submit_label": "Save changes"}

    def get_queryset(self):
        return Reminder.objects.filter(car__owner=self.owner)

    def get_success_url(self):
        return reverse("show_car", kwargs={"pk": self.object.car_id})


class DeleteReminderView(OwnerMixin, DeleteView):
    model = Reminder
    template_name = "project/confirm_delete.html"
    extra_context = {"title": "Delete reminder"}

    def get_queryset(self):
        return Reminder.objects.filter(car__owner=self.owner)

    def get_success_url(self):
        return reverse("show_car", kwargs={"pk": self.object.car_id})


# ------------------------------------------------------------------ report
class ReportView(OwnerMixin, TemplateView):
    """Spending reports: by category, by month, and cost per mile for each car."""

    template_name = "project/report.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        records = ServiceRecord.objects.filter(car__owner=self.owner)
        ctx["has_data"] = records.exists()
        if not ctx["has_data"]:
            return ctx

        # Chart 1: total spent per category
        category_names = dict(ServiceType.CATEGORY_CHOICES)
        by_category = (
            records.values("service_type__category")
            .annotate(total=Sum("cost"))
            .order_by("-total")
        )
        fig = go.Figure(
            go.Bar(
                x=[category_names[row["service_type__category"]] for row in by_category],
                y=[float(row["total"]) for row in by_category],
                marker_color=CHART_COLOR,
            )
        )
        fig.update_layout(
            title="Spending by category", yaxis_title="Total cost ($)", template="plotly_white"
        )
        ctx["category_chart"] = make_chart(fig, first=True)

        # Chart 2: total spent per month
        by_month = (
            records.annotate(month=TruncMonth("date"))
            .values("month")
            .annotate(total=Sum("cost"))
            .order_by("month")
        )
        # bars (not a line) so a single month of data still shows up clearly
        fig = go.Figure(
            go.Bar(
                x=[row["month"].strftime("%b %Y") for row in by_month],
                y=[float(row["total"]) for row in by_month],
                marker_color=CHART_COLOR,
            )
        )
        fig.update_layout(
            title="Spending by month", yaxis_title="Total cost ($)", template="plotly_white"
        )
        ctx["month_chart"] = make_chart(fig)

        # Table: cost per mile = total spent / miles between first and last logged service
        per_car = []
        for car in Car.objects.filter(owner=self.owner):
            car_records = car.service_records.all()
            total = float(car_records.aggregate(total=Sum("cost"))["total"] or 0)
            span = car_records.aggregate(lo=Min("mileage"), hi=Max("mileage"))
            miles = (span["hi"] - span["lo"]) if span["hi"] is not None else 0
            per_car.append(
                {
                    "car": car,
                    "total": total,
                    "miles": miles,
                    "cost_per_mile": round(total / miles, 3) if miles > 0 else None,
                }
            )
        ctx["per_car"] = per_car
        return ctx
