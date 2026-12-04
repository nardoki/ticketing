from decimal import Decimal
from rest_framework import serializers

from apps.events.models import Event, TicketType


class TicketTypeSerializer(serializers.ModelSerializer):
    sold = serializers.IntegerField(source="sold_count", read_only=True)
    remaining = serializers.IntegerField(read_only=True)

    class Meta:
        model = TicketType
        fields = [
            "id",
            "event",
            "name",
            "description",
            "price",
            "total_quantity",
            "sold",
            "remaining",
            "max_per_purchase",
            "sale_start",
            "sale_end",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "event", "sold", "remaining", "created_at", "updated_at"]

    def validate_price(self, value):
        if value < Decimal("0.00"):
            raise serializers.ValidationError("Price must be at least 0.")
        return value

    def validate_max_per_purchase(self, value):
        if value < 1:
            raise serializers.ValidationError("max_per_purchase must be at least 1.")
        return value

    def validate(self, attrs):
        sale_start = attrs.get("sale_start", getattr(self.instance, "sale_start", None))
        sale_end = attrs.get("sale_end", getattr(self.instance, "sale_end", None))
        if sale_start and sale_end and sale_end <= sale_start:
            raise serializers.ValidationError({"sale_end": "sale_end must be after sale_start."})

        total_qty = attrs.get("total_quantity", getattr(self.instance, "total_quantity", None))
        if self.instance is not None and total_qty is not None:
            if total_qty < self.instance.sold_count:
                raise serializers.ValidationError(
                    {"total_quantity": f"Cannot set total_quantity below sold count ({self.instance.sold_count})."}
                )
        return attrs


class EventSerializer(serializers.ModelSerializer):
    organizer_name = serializers.SerializerMethodField()
    ticket_types = TicketTypeSerializer(many=True, read_only=True)

    class Meta:
        model = Event
        fields = [
            "id",
            "organizer",
            "organizer_name",
            "title",
            "description",
            "category",
            "venue",
            "start_time",
            "end_time",
            "status",
            "image",
            "ticket_types",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "organizer", "organizer_name", "status", "ticket_types", "created_at", "updated_at"]

    def get_organizer_name(self, obj) -> str:
        profile = getattr(obj.organizer, "organizer_profile", None)
        if profile:
            return profile.organization_name
        return obj.organizer.full_name

    def validate(self, attrs):
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if start and end and end <= start:
            raise serializers.ValidationError({"end_time": "end_time must be after start_time."})
        return attrs
