from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.sales.views import (
    AttendeeTicketListView,
    BookingPaymentCreateView,
    BookingViewSet,
    OrganizerEventAttendanceView,
    POSEventListView,
    POSSaleListCreateView,
    PaymentSimulateView,
    ScannerAttendanceListView,
    ScannerEventListView,
    TicketDownloadView,
    TicketQRPngView,
    TicketValidateView,
)

router = DefaultRouter()
router.register("bookings", BookingViewSet, basename="bookings")

urlpatterns = [
    path("", include(router.urls)),
    path("bookings/<int:booking_id>/payments/", BookingPaymentCreateView.as_view(), name="booking-payments"),
    path("payments/<int:pk>/simulate/", PaymentSimulateView.as_view(), name="payment-simulate"),
    path("tickets/", AttendeeTicketListView.as_view(), name="attendee-tickets"),
    path("tickets/validate/", TicketValidateView.as_view(), name="ticket-validate"),
    path("tickets/<int:pk>/qr.png", TicketQRPngView.as_view(), name="ticket-qr-png"),
    path("tickets/<int:pk>/download/", TicketDownloadView.as_view(), name="ticket-download"),
    path("pos/events/", POSEventListView.as_view(), name="pos-events"),
    path("pos/sales/", POSSaleListCreateView.as_view(), name="pos-sales"),
    path("scanner/events/", ScannerEventListView.as_view(), name="scanner-events"),
    path("scanner/attendance/", ScannerAttendanceListView.as_view(), name="scanner-attendance"),
    path("organizer/events/<int:event_id>/attendance/", OrganizerEventAttendanceView.as_view(), name="organizer-event-attendance"),
]
