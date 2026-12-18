from django.db import connection, transaction
from rest_framework.exceptions import ValidationError

from .models import Approval, WorkOrder

Status = WorkOrder.Status
Stage = Approval.Stage


def lock_workflow():
    # A graph edit can affect multiple branches, including concurrent edits
    # to different orders. Serialize writes until the transaction commits.
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(74123)")


def validate_parents(order, parents):
    pending = {p.pk for p in parents}
    if len(pending) != len(parents):
        raise ValidationError({"parents": "Duplicate predecessor."})
    seen = set()
    while pending:
        if order.pk in pending:
            raise ValidationError({"parents": "Circular dependency."})
        seen.update(pending)
        ancestors = WorkOrder.objects.filter(pk__in=pending).values_list("parents", flat=True)
        pending = set(ancestors) - seen - {None}


@transaction.atomic
def save_order(data, instance=None):
    lock_workflow()
    order = WorkOrder.objects.get(pk=instance.pk) if instance else WorkOrder()
    if order.status in (Status.APPROVED, Status.COMPLETED):
        raise ValidationError("Approved orders cannot be edited.")
    parents = data.pop("parents", None)
    for field in ("title", "description", "workshop"):
        if field in data:
            setattr(order, field, data[field])
    if parents is not None:
        validate_parents(order, parents)
        ids = [p.pk for p in parents]
        waiting = WorkOrder.objects.filter(pk__in=ids).exclude(status=Status.COMPLETED).exists()
        order.status = Status.WAITING if waiting else Status.READY
    order.save()
    if parents is not None:
        order.parents.set(parents)
    return order


@transaction.atomic
def approve(pk, user, stage):
    lock_workflow()
    order = WorkOrder.objects.get(pk=pk)
    required = {Stage.PRODUCTION: Status.READY, Stage.QUALITY: Status.APPROVED}
    if order.status != required[stage]:
        raise ValidationError("Approval is not allowed at this stage.")
    if order.approvals.filter(user=user).exists():
        raise ValidationError("A different user must approve this stage.")

    order.approvals.create(user=user, stage=stage)
    order.status = Status.APPROVED if stage == Stage.PRODUCTION else Status.COMPLETED
    order.save(update_fields=["status"])
    if order.status == Status.COMPLETED:
        blocked = WorkOrder.objects.exclude(status=Status.COMPLETED)
        waiting = order.children.filter(status=Status.WAITING)
        waiting.exclude(parents__in=blocked).update(status=Status.READY)
    return order
