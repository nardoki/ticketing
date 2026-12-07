from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import pytest
from django.db import close_old_connections, connection
from rest_framework import status

from apps.events.models import StaffAssignment
from apps.finance.models import FinancialTransaction
from apps.sales.models import Booking, CheckIn, Ticket


@pytest.mark.django_db
def test_online_booking_payment_success_and_qr_privacy(api_client, attendee_user, make_user, published_event):
    tt = published_event.ticket_types.first()
    api_client.force_authenticate(user=attendee_user)

    bk_res = api_client.post(
        "/api/bookings/",
        {"event": published_event.id, "items": [{"ticket_type": tt.id, "quantity": 2}]},
        format="json",
    )
    assert bk_res.status_code == status.HTTP_201_CREATED
    assert bk_res.data["total_amount"] == "200.00"
    booking_id = bk_res.data["id"]

    pay_res = api_client.post(f"/api/bookings/{booking_id}/payments/")
    assert pay_res.status_code == status.HTTP_201_CREATED
    payment_id = pay_res.data["id"]

    sim_res = api_client.post(
        f"/api/payments/{payment_id}/simulate/",
        {"result": "success"},
        format="json",
    )
    assert sim_res.status_code == status.HTTP_200_OK
    assert sim_res.data["status"] == "success"

    # Duplicate simulate must return 409
    dup_res = api_client.post(
        f"/api/payments/{payment_id}/simulate/",
        {"result": "success"},
        format="json",
    )
    assert dup_res.status_code == status.HTTP_409_CONFLICT

    tickets = Ticket.objects.filter(booking_id=booking_id)
    assert tickets.count() == 2
    t = tickets.first()

    # QR PNG endpoint returns image/png for owner, 404 for another user
    qr_res = api_client.get(f"/api/tickets/{t.id}/qr.png")
    assert qr_res.status_code == status.HTTP_200_OK
    assert qr_res["Content-Type"] == "image/png"

    other_att = make_user("other_att@test.com", role="attendee")
    api_client.force_authenticate(user=other_att)
    assert api_client.get(f"/api/bookings/{booking_id}/").status_code == status.HTTP_404_NOT_FOUND
    assert api_client.get(f"/api/tickets/{t.id}/qr.png").status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_failed_payment_releases_inventory(api_client, attendee_user, published_event):
    tt = published_event.ticket_types.first()
    api_client.force_authenticate(user=attendee_user)

    bk_res = api_client.post(
        "/api/bookings/",
        {"event": published_event.id, "items": [{"ticket_type": tt.id, "quantity": 4}]},
        format="json",
    )
    booking_id = bk_res.data["id"]
    tt.refresh_from_db()
    assert tt.sold_count == 4

    pay_res = api_client.post(f"/api/bookings/{booking_id}/payments/")
    payment_id = pay_res.data["id"]

    sim_res = api_client.post(
        f"/api/payments/{payment_id}/simulate/",
        {"result": "failed"},
        format="json",
    )
    assert sim_res.status_code == status.HTTP_200_OK
    tt.refresh_from_db()
    assert tt.sold_count == 0


@pytest.mark.django_db
def test_pos_sale_and_scanner_validation(api_client, organizer_user, other_organizer, make_user, published_event):
    pos = make_user("pos@test.com", role="pos", created_by=organizer_user)
    scanner = make_user("scan@test.com", role="scanner", created_by=organizer_user)
    other_scanner = make_user("scan2@test.com", role="scanner", created_by=other_organizer)

    # Unassigned POS -> 404
    tt = published_event.ticket_types.first()
    api_client.force_authenticate(user=pos)
    unassigned = api_client.post(
        "/api/pos/sales/",
        {"event": published_event.id, "items": [{"ticket_type": tt.id, "quantity": 1}]},
        format="json",
    )
    assert unassigned.status_code == status.HTTP_404_NOT_FOUND

    StaffAssignment.objects.create(event=published_event, staff=pos, assigned_by=organizer_user)
    StaffAssignment.objects.create(event=published_event, staff=scanner, assigned_by=organizer_user)

    sale_res = api_client.post(
        "/api/pos/sales/",
        {"event": published_event.id, "items": [{"ticket_type": tt.id, "quantity": 1}]},
        format="json",
    )
    assert sale_res.status_code == status.HTTP_201_CREATED
    assert sale_res.data["source"] == "pos"
    assert sale_res.data["payments"][0]["method"] == "cash"
    qr_token = sale_res.data["tickets"][0]["qr_token"]

    # Wrong event scanner -> wrong_event
    api_client.force_authenticate(user=other_scanner)
    wrong_res = api_client.post("/api/tickets/validate/", {"qr_token": qr_token}, format="json")
    assert wrong_res.data["result"] == "wrong_event"

    # Assigned scanner -> valid, then already_used
    api_client.force_authenticate(user=scanner)
    ok_res = api_client.post("/api/tickets/validate/", {"qr_token": qr_token}, format="json")
    assert ok_res.data["result"] == "valid"

    dup_res = api_client.post("/api/tickets/validate/", {"qr_token": qr_token}, format="json")
    assert dup_res.data["result"] == "already_used"


@pytest.mark.django_db(transaction=True)
@pytest.mark.skipif(connection.vendor == "sqlite", reason="Concurrency tests require PostgreSQL")
def test_concurrent_oversell_duplicate_payment_and_checkin(make_user, organizer_user, published_event):
    from rest_framework.test import APIClient

    tt = published_event.ticket_types.first()
    tt.total_quantity = 3
    tt.save()

    buyers = [make_user(f"race{i}@test.com", role="attendee") for i in range(6)]

    def attempt_book(user):
        close_old_connections()
        client = APIClient()
        client.force_authenticate(user=user)
        res = client.post(
            "/api/bookings/",
            {"event": published_event.id, "items": [{"ticket_type": tt.id, "quantity": 1}]},
            format="json",
        )
        close_old_connections()
        return res.status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        codes = list(pool.map(attempt_book, buyers))

    assert codes.count(201) == 3
    assert codes.count(409) == 3
    tt.refresh_from_db()
    assert tt.sold_count == 3

    # Concurrent duplicate payment simulate
    bk = Booking.objects.first()
    c1 = APIClient()
    c1.force_authenticate(user=bk.buyer)
    pay = c1.post(f"/api/bookings/{bk.id}/payments/").data

    def attempt_sim(_):
        close_old_connections()
        client = APIClient()
        client.force_authenticate(user=bk.buyer)
        r = client.post(f"/api/payments/{pay['id']}/simulate/", {"result": "success"}, format="json")
        close_old_connections()
        return r.status_code

    with ThreadPoolExecutor(max_workers=3) as pool:
        sim_codes = list(pool.map(attempt_sim, range(3)))

    assert sim_codes.count(200) == 1
    assert sim_codes.count(409) == 2

    # Concurrent duplicate check-in
    scanner = make_user("race_scan@test.com", role="scanner", created_by=organizer_user)
    StaffAssignment.objects.create(event=published_event, staff=scanner, assigned_by=organizer_user)
    ticket = Ticket.objects.filter(booking=bk).first()

    def attempt_scan(_):
        close_old_connections()
        client = APIClient()
        client.force_authenticate(user=scanner)
        r = client.post("/api/tickets/validate/", {"qr_token": ticket.qr_token}, format="json")
        close_old_connections()
        return r.data["result"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        scan_results = list(pool.map(attempt_scan, range(2)))

    assert scan_results.count("valid") == 1
    assert scan_results.count("already_used") == 1
    assert CheckIn.objects.filter(ticket=ticket).count() == 1
