from rest_framework import filters, mixins, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .models import Approval, WorkOrder
from .serializers import ApprovalSerializer, DetailSerializer, OrderSerializer
from .services import approve


class OrderPermission(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated:
            return False
        if user.is_superuser:
            return True
        roles = {"Administrator"}
        if request.method in permissions.SAFE_METHODS:
            roles.update(["Production", "Quality Control"])
        elif view.action == "production":
            roles.add("Production")
        elif view.action == "quality":
            roles.add("Quality Control")
        return user.groups.filter(name__in=roles).exists()


class OrderViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin,
                   mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    permission_classes = [OrderPermission]
    filter_backends = [filters.SearchFilter]
    search_fields = ["title", "description"]
    lookup_value_regex = "[0-9]+"

    def get_serializer_class(self):
        return DetailSerializer if self.action == "retrieve" else OrderSerializer

    def get_queryset(self):
        orders = WorkOrder.objects.order_by("-id").prefetch_related("parents")
        if self.action == "retrieve":
            return orders.prefetch_related("approvals__user")
        if self.action == "list":
            params = self.request.query_params
            if "status" in params:
                if params["status"] not in WorkOrder.Status.values:
                    raise ValidationError({"status": "Invalid status."})
                orders = orders.filter(status=params["status"])
            if "workshop" in params:
                value = params["workshop"]
                if not value.isdecimal() or len(value) > 18:
                    raise ValidationError({"workshop": "Invalid workshop ID."})
                orders = orders.filter(workshop_id=value)
        return orders

    @action(detail=True, methods=["post"])
    def production(self, request, pk=None):
        order = approve(self.get_object().pk, request.user, Approval.Stage.PRODUCTION)
        return Response(OrderSerializer(order).data)

    @action(detail=True, methods=["post"])
    def quality(self, request, pk=None):
        order = approve(self.get_object().pk, request.user, Approval.Stage.QUALITY)
        return Response(OrderSerializer(order).data)

    @action(detail=True)
    def history(self, request, pk=None):
        approvals = self.get_object().approvals.select_related("user")
        return Response(ApprovalSerializer(approvals, many=True).data)
