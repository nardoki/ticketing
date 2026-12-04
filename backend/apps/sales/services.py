import io
import secrets
import uuid
from decimal import Decimal

import qrcode
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers

from apps.common.exceptions import ConflictError
from apps.events.models import Event, StaffAssignment, TicketType
from apps.finance.services import record_sale
from apps.sales.models import Booking, BookingItem, CheckIn, Payment, Ticket


def generate_booking_reference() -> str:
    return f"BK-{uuid.uuid4().hex[:10].upper()}"


def generate_transaction_ref() -> str:
    return f"TXN-{uuid.uuid4().hex[:12].upper()}"


def generate_ticket_number() -> str:
    return f"TKT-{uuid.uuid4().hex[:10].upper()}"


def generate_qr_token() -> str:
    return secrets.token_urlsafe(32)


def _lock_and_reserve_items(event: Event, raw_items: list[dict]):
    """
    Aggregate items by ticket_type, lock TicketType rows in ID order,
    validate sale window, max_per_purchase, and remaining inventory,
    and increment sold_count. Returns (lines, total_amount).
    """
    qty_by_id: dict[int, int] = {}
    for item in raw_items:
        tt_id = item["ticket_type"]
        qty = item["quantity"]
        qty_by_id[tt_id] = qty_by_id.get(tt_id, 0) + qty

    sorted_ids = sorted(qty_by_id.keys())
    locked_tts = list(
        TicketType.objects.select_for_update()
        .filter(id__in=sorted_ids, event=event)
        .order_by("id")
    )
    tt_map = {tt.id: tt for tt in locked_tts}

    if len(tt_map) != len(sorted_ids):
        raise serializers.ValidationError(
            {"items": "One or more ticket types do not belong to this event."}
        )

    now = timezone.now()
    lines = []
    total_amount = Decimal("0.00")

    for tt_id in sorted_ids:
        tt = tt_map[tt_id]
        qty = qty_by_id[tt_id]
        if qty < 1:
            raise serializers.ValidationError({"items": "Quantity must be at least 1."})
        if qty > tt.max_per_purchase:
            raise serializers.ValidationError(
                {"items": f"Quantity for '{tt.name}' exceeds max per purchase ({tt.max_per_purchase})."}
            )
        if not (tt.sale_start <= now <= tt.sale_end):
            raise ConflictError(f"Ticket type '{tt.name}' is outside its sale window.")
        if tt.remaining < qty:
            raise ConflictError(f"Not enough tickets remaining for '{tt.name}'.")

        tt.sold_count += qty
        tt.save(update_fields=["sold_count", "updated_at"])

        subtotal = (tt.price * qty).quantize(Decimal("0.01"))
        total_amount += subtotal
        lines.append((tt, qty, tt.price, subtotal))

    return lines, total_amount


def _issue_tickets_for_booking(booking: Booking):
    tickets_to_create = []
    for item in booking.items.select_related("ticket_type").all():
        for _ in range(item.quantity):
            tickets_to_create.append(
                Ticket(
                    booking=booking,
                    booking_item=item,
                    event=booking.event,
                    ticket_type=item.ticket_type,
                    owner=booking.buyer,
                    ticket_number=generate_ticket_number(),
                    qr_token=generate_qr_token(),
                    status=Ticket.Status.VALID,
                )
            )
    Ticket.objects.bulk_create(tickets_to_create)


def create_online_booking(*, user, event: Event, items: list[dict]) -> Booking:
    with transaction.atomic():
        locked_event = Event.objects.select_for_update().get(pk=event.pk)
        if locked_event.status != Event.Status.PUBLISHED:
            raise ConflictError("Event is not available for booking.")

        lines, total_amount = _lock_and_reserve_items(locked_event, items)

        booking = Booking.objects.create(
            booking_reference=generate_booking_reference(),
            event=locked_event,
            buyer=user,
            source=Booking.Source.ONLINE,
            status=Booking.Status.PENDING,
            total_amount=total_amount,
        )
        for tt, qty, unit_price, subtotal in lines:
            BookingItem.objects.create(
                booking=booking,
                ticket_type=tt,
                quantity=qty,
                unit_price=unit_price,
                subtotal=subtotal,
            )
    return booking


def create_online_payment(*, booking_id: int, user) -> Payment:
    with transaction.atomic():
        booking = (
            Booking.objects.select_for_update()
            .filter(pk=booking_id, buyer=user, source=Booking.Source.ONLINE)
            .first()
        )
        if booking is None:
            return None
        if booking.status != Booking.Status.PENDING:
            raise ConflictError("Only pending bookings can be paid.")
        if Payment.objects.filter(booking=booking, status=Payment.Status.PENDING).exists():
            raise ConflictError("A pending payment already exists for this booking.")

        payment = Payment.objects.create(
            booking=booking,
            method=Payment.Method.SIMULATED_ONLINE,
            status=Payment.Status.PENDING,
            amount=booking.total_amount,
            transaction_ref=generate_transaction_ref(),
        )
    return payment


def simulate_online_payment(*, payment_id: int, user, result: str) -> Payment:
    with transaction.atomic():
        payment = (
            Payment.objects.select_for_update()
            .select_related("booking", "booking__event", "booking__event__organizer")
            .filter(pk=payment_id, booking__buyer=user, method=Payment.Method.SIMULATED_ONLINE)
            .first()
        )
        if payment is None:
            return None

        booking = Booking.objects.select_for_update().get(pk=payment.booking_id)

        if payment.status != Payment.Status.PENDING:
            raise ConflictError("Payment has already been processed.")

        now = timezone.now()
        if result == "success":
            payment.status = Payment.Status.SUCCESS
            payment.processed_at = now
            payment.save(update_fields=["status", "processed_at"])

            booking.status = Booking.Status.CONFIRMED
            booking.save(update_fields=["status", "updated_at"])

            _issue_tickets_for_booking(booking)
            record_sale(booking)
        else:
            payment.status = Payment.Status.FAILED
            payment.processed_at = now
            payment.save(update_fields=["status", "processed_at"])

            booking.status = Booking.Status.FAILED
            booking.save(update_fields=["status", "updated_at"])

            # Release reserved inventory in deterministic ID order
            items = list(booking.items.all())
            tt_ids = sorted({item.ticket_type_id for item in items})
            locked_tts = {
                tt.id: tt
                for tt in TicketType.objects.select_for_update().filter(id__in=tt_ids).order_by("id")
            }
            for item in items:
                tt = locked_tts[item.ticket_type_id]
                tt.sold_count = max(0, tt.sold_count - item.quantity)
                tt.save(update_fields=["sold_count", "updated_at"])

    return payment


def create_pos_sale(*, staff_user, event: Event, items: list[dict]) -> Booking:
    with transaction.atomic():
        locked_event = Event.objects.select_for_update().get(pk=event.pk)
        if locked_event.status != Event.Status.PUBLISHED:
            raise ConflictError("Event is not available for POS sales.")

        lines, total_amount = _lock_and_reserve_items(locked_event, items)

        booking = Booking.objects.create(
            booking_reference=generate_booking_reference(),
            event=locked_event,
            buyer=None,
            sold_by=staff_user,
            source=Booking.Source.POS,
            status=Booking.Status.CONFIRMED,
            total_amount=total_amount,
        )
        for tt, qty, unit_price, subtotal in lines:
            BookingItem.objects.create(
                booking=booking,
                ticket_type=tt,
                quantity=qty,
                unit_price=unit_price,
                subtotal=subtotal,
            )

        Payment.objects.create(
            booking=booking,
            method=Payment.Method.CASH,
            status=Payment.Status.SUCCESS,
            amount=total_amount,
            transaction_ref=generate_transaction_ref(),
            processed_at=timezone.now(),
        )
        _issue_tickets_for_booking(booking)
        record_sale(booking)

    return booking


def validate_ticket_scan(*, scanner_user, qr_token: str = "", ticket_number: str = "") -> dict:
    token = (qr_token or "").strip()
    t_num = (ticket_number or "").strip()

    with transaction.atomic():
        qs = Ticket.objects.select_for_update().select_related("event", "ticket_type")
        ticket = None
        if token:
            ticket = qs.filter(qr_token=token).first()
            if ticket is None and not t_num:
                # Also allow entering ticket_number into qr_token input box
                ticket = qs.filter(ticket_number=token).first()
        elif t_num:
            ticket = qs.filter(ticket_number=t_num).first()

        if ticket is None:
            return {"result": "invalid", "checked_in_at": None, "ticket": None}

        is_assigned = StaffAssignment.objects.filter(
            event_id=ticket.event_id,
            staff=scanner_user,
        ).exists()
        if not is_assigned:
            return {"result": "wrong_event", "checked_in_at": None, "ticket": None}

        limited_ticket = {
            "id": ticket.id,
            "ticket_number": ticket.ticket_number,
            "ticket_type": ticket.ticket_type.name,
            "event_id": ticket.event_id,
            "event_title": ticket.event.title,
            "status": ticket.status,
        }

        if ticket.event.status == Event.Status.CANCELLED or ticket.status == Ticket.Status.CANCELLED:
            return {"result": "cancelled", "checked_in_at": None, "ticket": limited_ticket}

        if ticket.status == Ticket.Status.USED:
            existing = CheckIn.objects.filter(ticket=ticket).first()
            return {
                "result": "already_used",
                "checked_in_at": existing.scanned_at if existing else None,
                "ticket": limited_ticket,
            }

        try:
            with transaction.atomic():
                check_in = CheckIn.objects.create(
                    ticket=ticket,
                    event=ticket.event,
                    scanned_by=scanner_user,
                )
        except IntegrityError:
            existing = CheckIn.objects.filter(ticket=ticket).first()
            return {
                "result": "already_used",
                "checked_in_at": existing.scanned_at if existing else None,
                "ticket": limited_ticket,
            }

        ticket.status = Ticket.Status.USED
        ticket.save(update_fields=["status"])
        limited_ticket["status"] = Ticket.Status.USED

        return {
            "result": "valid",
            "checked_in_at": check_in.scanned_at,
            "ticket": limited_ticket,
        }


def render_qr_png_bytes(qr_token: str) -> bytes:
    """
    Generate a PNG image containing ONLY Ticket.qr_token.
    """
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(qr_token)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
