from rest_framework import serializers

from apps.sales.models import Booking, BookingItem, CheckIn, Payment, Ticket


class BookingItemInputSerializer(serializers.Serializer):
    ticket_type = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1)


class CreateBookingSerializer(serializers.Serializer):
    event = serializers.IntegerField(min_value=1)
    items = BookingItemInputSerializer(many=True, allow_empty=False)


class BookingItemSerializer(serializers.ModelSerializer):
    ticket_type_name = serializers.CharField(source="ticket_type.name", read_only=True)

    class Meta:
        model = BookingItem
        fields = ["id", "ticket_type", "ticket_type_name", "quantity", "unit_price", "subtotal"]


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "id",
            "booking",
            "method",
            "status",
            "amount",
            "transaction_ref",
            "processed_at",
            "created_at",
        ]


class TicketSerializer(serializers.ModelSerializer):
    event_title = serializers.CharField(source="event.title", read_only=True)
    event_venue = serializers.CharField(source="event.venue", read_only=True)
    event_start_time = serializers.DateTimeField(source="event.start_time", read_only=True)
    ticket_type_name = serializers.CharField(source="ticket_type.name", read_only=True)
    booking_reference = serializers.CharField(source="booking.booking_reference", read_only=True)
    checked_in_at = serializers.SerializerMethodField()

    class Meta:
        model = Ticket
        fields = [
            "id",
            "ticket_number",
            "qr_token",
            "status",
            "event",
            "event_title",
            "event_venue",
            "event_start_time",
            "ticket_type",
            "ticket_type_name",
            "booking",
            "booking_reference",
            "checked_in_at",
            "created_at",
        ]

    def get_checked_in_at(self, obj):
        check_in = getattr(obj, "check_in", None)
        return check_in.scanned_at if check_in else None


class BookingSerializer(serializers.ModelSerializer):
    event_title = serializers.CharField(source="event.title", read_only=True)
    event_start_time = serializers.DateTimeField(source="event.start_time", read_only=True)
    event_venue = serializers.CharField(source="event.venue", read_only=True)
    buyer_email = serializers.EmailField(source="buyer.email", read_only=True, allow_null=True)
    sold_by_email = serializers.EmailField(source="sold_by.email", read_only=True, allow_null=True)
    items = BookingItemSerializer(many=True, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)
    tickets = TicketSerializer(many=True, read_only=True)

    class Meta:
        model = Booking
        fields = [
            "id",
            "booking_reference",
            "event",
            "event_title",
            "event_start_time",
            "event_venue",
            "buyer",
            "buyer_email",
            "sold_by",
            "sold_by_email",
            "source",
            "status",
            "total_amount",
            "items",
            "payments",
            "tickets",
            "created_at",
            "updated_at",
        ]


class SimulatePaymentSerializer(serializers.Serializer):
    result = serializers.ChoiceField(choices=["success", "failed"])


class ValidateTicketSerializer(serializers.Serializer):
    qr_token = serializers.CharField(required=False, allow_blank=True, default="")
    ticket_number = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if not (attrs.get("qr_token", "").strip() or attrs.get("ticket_number", "").strip()):
            raise serializers.ValidationError("Either qr_token or ticket_number is required.")
        return attrs


class LimitedTicketSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    ticket_number = serializers.CharField()
    ticket_type = serializers.CharField()
    event_id = serializers.IntegerField()
    event_title = serializers.CharField()
    status = serializers.CharField()


class ValidateTicketResponseSerializer(serializers.Serializer):
    result = serializers.ChoiceField(
        choices=["valid", "invalid", "already_used", "wrong_event", "cancelled"]
    )
    checked_in_at = serializers.DateTimeField(allow_null=True)
    ticket = LimitedTicketSerializer(allow_null=True)


class CheckInSerializer(serializers.ModelSerializer):
    ticket_number = serializers.CharField(source="ticket.ticket_number", read_only=True)
    ticket_type_name = serializers.CharField(source="ticket.ticket_type.name", read_only=True)
    event_title = serializers.CharField(source="event.title", read_only=True)
    scanned_by_email = serializers.EmailField(source="scanned_by.email", read_only=True)

    class Meta:
        model = CheckIn
        fields = [
            "id",
            "ticket",
            "ticket_number",
            "ticket_type_name",
            "event",
            "event_title",
            "scanned_by",
            "scanned_by_email",
            "scanned_at",
        ]
