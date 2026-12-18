# File: seed_service_types.py
# Author: Alen Denny (adenny@bu.edu)
# Description: Fills the ServiceType table with common maintenance items. Safe to run
#   many times (it only adds the ones that are missing). Runs on every deploy.

from django.core.management.base import BaseCommand

from project.models import ServiceType

# (name, category, default miles between services, default months between services)
SERVICE_TYPES = [
    ("Oil change", "engine", 5000, 6),
    ("Engine air filter", "engine", 15000, 12),
    ("Spark plugs", "engine", 60000, 60),
    ("Brake pads", "brakes", 40000, 36),
    ("Brake rotors", "brakes", 70000, 72),
    ("Tire rotation", "tires", 7500, 6),
    ("Tire replacement", "tires", 50000, 60),
    ("Wheel alignment", "tires", None, 12),
    ("Coolant flush", "fluids", 30000, 24),
    ("Brake fluid flush", "fluids", 30000, 24),
    ("Transmission fluid", "fluids", 60000, 48),
    ("Cabin air filter", "other", 15000, 12),
    ("Battery replacement", "other", None, 48),
    ("Wiper blades", "other", None, 12),
]


class Command(BaseCommand):
    help = "Add the standard service types if they are missing."

    def handle(self, *args, **options):
        created = 0
        for name, category, miles, months in SERVICE_TYPES:
            _, was_created = ServiceType.objects.get_or_create(
                name=name,
                defaults={
                    "category": category,
                    "default_interval_miles": miles,
                    "default_interval_months": months,
                },
            )
            created += was_created
        self.stdout.write(f"Service types: {created} added, {len(SERVICE_TYPES) - created} already there.")
