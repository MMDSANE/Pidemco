from django.conf import settings
from django.db import models


class Workshop(models.Model):
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class WorkOrder(models.Model):
    class Status(models.TextChoices):
        WAITING = "WAITING_FOR_PREDECESSOR"
        READY = "READY_FOR_PRODUCTION_APPROVAL"
        APPROVED = "PRODUCTION_APPROVED"
        COMPLETED = "COMPLETED"

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    workshop = models.ForeignKey(Workshop, on_delete=models.PROTECT)
    parents = models.ManyToManyField("self", symmetrical=False, related_name="children", blank=True)
    status = models.CharField(max_length=32, choices=Status, default=Status.READY, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class Approval(models.Model):
    class Stage(models.TextChoices):
        PRODUCTION = "production"
        QUALITY = "quality"

    order = models.ForeignKey(WorkOrder, related_name="approvals", on_delete=models.PROTECT)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    stage = models.CharField(max_length=10, choices=Stage)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["order", "stage"], name="unique_order_stage"),
            models.UniqueConstraint(fields=["order", "user"], name="unique_order_approver"),
        ]
