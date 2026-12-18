from rest_framework import serializers

from .models import Approval, WorkOrder
from .services import save_order


class ApprovalSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username")

    class Meta:
        model = Approval
        fields = ("id", "stage", "user", "username", "created_at")


class OrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkOrder
        fields = ("id", "title", "description", "workshop", "parents", "status", "created_at")

    def validate(self, attrs):
        if "status" in self.initial_data:
            raise serializers.ValidationError({"status": "Status is managed automatically."})
        return attrs

    def create(self, validated_data):
        return save_order(validated_data)

    def update(self, instance, validated_data):
        return save_order(validated_data, instance)


class DetailSerializer(OrderSerializer):
    approvals = ApprovalSerializer(many=True, read_only=True)

    class Meta(OrderSerializer.Meta):
        fields = OrderSerializer.Meta.fields + ("approvals",)
