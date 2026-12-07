from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsApprovedOrganizer, IsAttendee, IsPOS, IsScanner
from apps.events.models import Event, StaffAssignment, TicketType
from apps.events.serializers import EventSerializer
from apps.sales.models import Booking, CheckIn, Ticket
from apps.sales.serializers import (
    BookingSerializer,
    CheckInSerializer,
    CreateBookingSerializer,
    PaymentSerializer,
    SimulatePaymentSerializer,
    TicketSerializer,
    ValidateTicketResponseSerializer,
    ValidateTicketSerializer,
)
from apps.sales.services import (
    create_online_booking,
    create_online_payment,
    create_pos_sale,
    render_qr_png_bytes,
    simulate_online_payment,
    validate_ticket_scan,
)


class BookingViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = BookingSerializer

    def get_permissions(self):
        if self.action == "create":
            return [IsAttendee()]
        return [IsAuthenticated()]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Booking.objects.none()
        user = self.request.user
        base = Booking.objects.select_related("event", "buyer", "sold_by").prefetch_related(
            "items__ticket_type", "payments", "tickets__ticket_type", "tickets__check_in"
        )
        if user.role == "admin":
            return base.all()
        if user.role == "organizer":
            profile = getattr(user, "organizer_profile", None)
            if profile and profile.status == "approved":
                return base.filter(event__organizer=user)
            return base.none()
        if user.role == "attendee":
            return base.filter(buyer=user)
        return base.none()

    @extend_schema(request=CreateBookingSerializer, responses={201: BookingSerializer})
    def create(self, request, *args, **kwargs):
        serializer = CreateBookingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        event = generics.get_object_or_404(
            Event.objects.filter(status=Event.Status.PUBLISHED),
            pk=serializer.validated_data["event"],
        )
        booking = create_online_booking(
            user=request.user,
            event=event,
            items=serializer.validated_data["items"],
        )
        booking = self.get_queryset().get(pk=booking.pk)
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


class TicketValidateView(APIView):
    permission_classes = [IsScanner]

    @extend_schema(request=ValidateTicketSerializer, responses={200: ValidateTicketResponseSerializer})
    def post(self, request):
        serializer = ValidateTicketSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        outcome = validate_ticket_scan(
            scanner_user=request.user,
            qr_token=serializer.validated_data.get("qr_token", ""),
            ticket_number=serializer.validated_data.get("ticket_number", ""),
        )
        return Response(outcome, status=status.HTTP_200_OK)


class ScannerEventListView(generics.ListAPIView):
    permission_classes = [IsScanner]
    serializer_class = EventSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Event.objects.none()
        return (
            Event.objects.filter(staff_assignments__staff=self.request.user)
            .select_related("organizer", "organizer__organizer_profile")
            .prefetch_related("ticket_types")
            .distinct()
        )


class ScannerAttendanceListView(generics.ListAPIView):
    permission_classes = [IsScanner]
    serializer_class = CheckInSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return CheckIn.objects.none()
        qs = (
            CheckIn.objects.filter(event__staff_assignments__staff=self.request.user)
            .select_related("ticket", "ticket__ticket_type", "event", "scanned_by")
            .distinct()
        )
        event_id = self.request.query_params.get("event")
        if event_id:
            qs = qs.filter(event_id=event_id)
        return qs


class OrganizerEventAttendanceView(APIView):
    permission_classes = [IsApprovedOrganizer]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request, event_id):
        event = generics.get_object_or_404(
            Event.objects.filter(organizer=request.user),
            pk=event_id,
        )
        total_tickets = Ticket.objects.filter(event=event).exclude(status=Ticket.Status.CANCELLED).count()
        checked_in = CheckIn.objects.filter(event=event).count()
        by_type = list(
            TicketType.objects.filter(event=event).annotate(
                issued=Count("tickets", filter=~Q(tickets__status=Ticket.Status.CANCELLED), distinct=True),
                checked_in=Count("tickets__check_in", distinct=True),
            ).values("id", "name", "total_quantity", "sold_count", "issued", "checked_in")
        )
        recent_check_ins = CheckIn.objects.filter(event=event).select_related(
            "ticket", "ticket__ticket_type", "event", "scanned_by"
        )[:50]
        return Response(
            {
                "event_id": event.id,
                "event_title": event.title,
                "total_tickets": total_tickets,
                "checked_in": checked_in,
                "remaining_to_check_in": max(0, total_tickets - checked_in),
                "by_ticket_type": by_type,
                "recent_check_ins": CheckInSerializer(recent_check_ins, many=True).data,
            }
        )


class BookingPaymentCreateView(APIView):
    permission_classes = [IsAttendee]

    @extend_schema(request=None, responses={201: PaymentSerializer})
    def post(self, request, booking_id):
        payment = create_online_payment(booking_id=booking_id, user=request.user)
        if payment is None:
            raise Http404("Booking not found.")
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)


class PaymentSimulateView(APIView):
    permission_classes = [IsAttendee]

    @extend_schema(request=SimulatePaymentSerializer, responses={200: PaymentSerializer})
    def post(self, request, pk):
        serializer = SimulatePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = simulate_online_payment(
            payment_id=pk,
            user=request.user,
            result=serializer.validated_data["result"],
        )
        if payment is None:
            raise Http404("Payment not found.")
        return Response(PaymentSerializer(payment).data, status=status.HTTP_200_OK)


class AttendeeTicketListView(generics.ListAPIView):
    permission_classes = [IsAttendee]
    serializer_class = TicketSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Ticket.objects.none()
        return (
            Ticket.objects.select_related("event", "ticket_type", "booking", "check_in")
            .filter(owner=self.request.user)
        )


class TicketQRPngView(APIView):
    permission_classes = [IsAttendee]

    @extend_schema(responses={200: bytes})
    def get(self, request, pk):
        ticket = generics.get_object_or_404(
            Ticket.objects.filter(owner=request.user),
            pk=pk,
        )
        png_bytes = render_qr_png_bytes(ticket.qr_token)
        return HttpResponse(png_bytes, content_type="image/png")


class TicketDownloadView(APIView):
    permission_classes = [IsAttendee]

    @extend_schema(responses={200: bytes})
    def get(self, request, pk):
        ticket = generics.get_object_or_404(
            Ticket.objects.filter(owner=request.user),
            pk=pk,
        )
        png_bytes = render_qr_png_bytes(ticket.qr_token)
        response = HttpResponse(png_bytes, content_type="image/png")
        response["Content-Disposition"] = f'attachment; filename="{ticket.ticket_number}.png"'
        return response


class POSEventListView(generics.ListAPIView):
    permission_classes = [IsPOS]
    serializer_class = EventSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Event.objects.none()
        return (
            Event.objects.filter(
                staff_assignments__staff=self.request.user,
                status=Event.Status.PUBLISHED,
            )
            .select_related("organizer", "organizer__organizer_profile")
            .prefetch_related("ticket_types")
            .distinct()
        )


class POSSaleListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsPOS]
    serializer_class = BookingSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Booking.objects.none()
        return (
            Booking.objects.filter(sold_by=self.request.user, source=Booking.Source.POS)
            .select_related("event", "buyer", "sold_by")
            .prefetch_related("items__ticket_type", "payments", "tickets__ticket_type", "tickets__check_in")
        )

    @extend_schema(request=CreateBookingSerializer, responses={201: BookingSerializer})
    def create(self, request, *args, **kwargs):
        serializer = CreateBookingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        event = generics.get_object_or_404(
            Event.objects.filter(
                staff_assignments__staff=request.user,
                status=Event.Status.PUBLISHED,
            ).distinct(),
            pk=serializer.validated_data["event"],
        )
        booking = create_pos_sale(
            staff_user=request.user,
            event=event,
            items=serializer.validated_data["items"],
        )
        booking = self.get_queryset().get(pk=booking.pk)
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


class TicketValidateView(APIView):
    permission_classes = [IsScanner]

    @extend_schema(request=ValidateTicketSerializer, responses={200: ValidateTicketResponseSerializer})
    def post(self, request):
        serializer = ValidateTicketSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        outcome = validate_ticket_scan(
            scanner_user=request.user,
            qr_token=serializer.validated_data.get("qr_token", ""),
            ticket_number=serializer.validated_data.get("ticket_number", ""),
        )
        return Response(outcome, status=status.HTTP_200_OK)


class ScannerEventListView(generics.ListAPIView):
    permission_classes = [IsScanner]
    serializer_class = EventSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Event.objects.none()
        return (
            Event.objects.filter(staff_assignments__staff=self.request.user)
            .select_related("organizer", "organizer__organizer_profile")
            .prefetch_related("ticket_types")
            .distinct()
        )


class ScannerAttendanceListView(generics.ListAPIView):
    permission_classes = [IsScanner]
    serializer_class = CheckInSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return CheckIn.objects.none()
        qs = (
            CheckIn.objects.filter(event__staff_assignments__staff=self.request.user)
            .select_related("ticket", "ticket__ticket_type", "event", "scanned_by")
            .distinct()
        )
        event_id = self.request.query_params.get("event")
        if event_id:
            qs = qs.filter(event_id=event_id)
        return qs


class OrganizerEventAttendanceView(APIView):
    permission_classes = [IsApprovedOrganizer]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request, event_id):
        event = generics.get_object_or_404(
            Event.objects.filter(organizer=request.user),
            pk=event_id,
        )
        total_tickets = Ticket.objects.filter(event=event).exclude(status=Ticket.Status.CANCELLED).count()
        checked_in = CheckIn.objects.filter(event=event).count()
        by_type = list(
            TicketType.objects.filter(event=event).annotate(
                issued=Count("tickets", filter=~Q(tickets__status=Ticket.Status.CANCELLED), distinct=True),
                checked_in=Count("tickets__check_in", distinct=True),
            ).values("id", "name", "total_quantity", "sold_count", "issued", "checked_in")
        )
        recent_check_ins = CheckIn.objects.filter(event=event).select_related(
            "ticket", "ticket__ticket_type", "event", "scanned_by"
        )[:50]
        return Response(
            {
                "event_id": event.id,
                "event_title": event.title,
                "total_tickets": total_tickets,
                "checked_in": checked_in,
                "remaining_to_check_in": max(0, total_tickets - checked_in),
                "by_ticket_type": by_type,
                "recent_check_ins": CheckInSerializer(recent_check_ins, many=True).data,
            }
        )
