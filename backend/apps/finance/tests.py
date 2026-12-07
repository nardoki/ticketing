from decimal import Decimal
import pytest
from django.db.models import Sum
from rest_framework import status

from apps.finance.models import FinancialTransaction, PayoutAccount, PayoutRequest, PlatformSettings
from apps.sales.models import Booking
from apps.sales.services import create_online_booking, create_online_payment, simulate_online_payment


@pytest.mark.django_db
def test_balance_payout_lifecycle_and_ledger_consistency(
    api_client, admin_user, organizer_user, attendee_user, published_event
):
    settings_obj = PlatformSettings.get_solo()
    settings_obj.platform_fee_percent = Decimal("10.00")
    settings_obj.save()

    tt = published_event.ticket_types.first()  # price 100.00
    bk = create_online_booking(
        user=attendee_user,
        event=published_event,
        items=[{"ticket_type": tt.id, "quantity": 2}],
    )
    pay = create_online_payment(booking_id=bk.id, user=attendee_user)
    simulate_online_payment(payment_id=pay.id, user=attendee_user, result="success")

    # Gross = 200.00, Fee (10%) = 20.00, Net = 180.00
    api_client.force_authenticate(user=organizer_user)
    bal_res = api_client.get("/api/organizer/balance/")
    assert bal_res.status_code == status.HTTP_200_OK
    assert bal_res.data["gross"] == "200.00"
    assert bal_res.data["fees"] == "20.00"
    assert bal_res.data["net"] == "180.00"
    assert bal_res.data["available"] == "180.00"

    acc = PayoutAccount.objects.create(
        organizer=organizer_user,
        bank_or_provider="CBE",
        account_name="Org One",
        account_number="123456",
    )

    # Over-balance payout rejected (409)
    over_res = api_client.post(
        "/api/organizer/payouts/",
        {"payout_account": acc.id, "amount": "181.00"},
        format="json",
    )
    assert over_res.status_code == status.HTTP_409_CONFLICT

    # Valid payout 100.00 reserves pending balance
    p1_res = api_client.post(
        "/api/organizer/payouts/",
        {"payout_account": acc.id, "amount": "100.00"},
        format="json",
    )
    assert p1_res.status_code == status.HTTP_201_CREATED
    p1_id = p1_res.data["id"]

    bal_after_p1 = api_client.get("/api/organizer/balance/").data
    assert bal_after_p1["pending_payouts"] == "100.00"
    assert bal_after_p1["available"] == "80.00"

    # Second payout of 90.00 exceeds remaining 80.00 -> 409
    p2_over = api_client.post(
        "/api/organizer/payouts/",
        {"payout_account": acc.id, "amount": "90.00"},
        format="json",
    )
    assert p2_over.status_code == status.HTTP_409_CONFLICT

    # Request 50.00 and have admin reject -> releases 50.00 back to available, no ledger row
    p2_res = api_client.post(
        "/api/organizer/payouts/",
        {"payout_account": acc.id, "amount": "50.00"},
        format="json",
    )
    p2_id = p2_res.data["id"]

    api_client.force_authenticate(user=admin_user)
    rej_res = api_client.post(f"/api/admin/payouts/{p2_id}/reject/", {"admin_notes": "Later"}, format="json")
    assert rej_res.status_code == status.HTTP_200_OK
    assert not FinancialTransaction.objects.filter(payout_request_id=p2_id).exists()

    # Approve p1 -> writes PAYOUT row; repeat approve -> 409
    app_res = api_client.post(f"/api/admin/payouts/{p1_id}/approve/", {"admin_notes": "Paid"}, format="json")
    assert app_res.status_code == status.HTTP_200_OK
    assert api_client.post(f"/api/admin/payouts/{p1_id}/approve/").status_code == status.HTTP_409_CONFLICT

    # Ledger consistency check
    confirmed_sum = Booking.objects.filter(status=Booking.Status.CONFIRMED).aggregate(t=Sum("total_amount"))["t"]
    sale_sum = FinancialTransaction.objects.filter(transaction_type="SALE").aggregate(t=Sum("amount"))["t"]
    fee_sum = FinancialTransaction.objects.filter(transaction_type="PLATFORM_FEE").aggregate(t=Sum("amount"))["t"]
    payout_sum = FinancialTransaction.objects.filter(transaction_type="PAYOUT").aggregate(t=Sum("amount"))["t"]

    assert sale_sum == confirmed_sum
    assert payout_sum == Decimal("100.00")
    assert sale_sum - fee_sum - payout_sum == Decimal("80.00")
