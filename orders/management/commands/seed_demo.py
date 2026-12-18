from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from django.db import transaction

from orders.models import Workshop, WorkOrder
from orders.services import save_order


class Command(BaseCommand):
    help = "Create local demo accounts and sample work orders."

    @transaction.atomic
    def handle(self, *args, **options):
        for name, role in [("admin", "Administrator"), ("production", "Production"),
                           ("quality", "Quality Control")]:
            group, _ = Group.objects.get_or_create(name=role)
            username = f"demo_{name}"
            if User.objects.filter(username=username).exists():
                self.stdout.write(f"Skipped existing user {username}")
                continue
            user = User.objects.create_user(username, password="Demo-local-123!")
            user.groups.add(group)

        shop, _ = Workshop.objects.get_or_create(name="Demo workshop")
        if not WorkOrder.objects.filter(workshop=shop).exists():
            parent = save_order({"title": "Cut sheet", "workshop": shop})
            save_order({"title": "Assemble", "workshop": shop, "parents": [parent]})
        self.stdout.write(f"workshop_id={shop.pk}")
