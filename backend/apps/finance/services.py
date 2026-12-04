from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.db.models import Sum

from apps.finance.models import FinancialTransaction, PayoutRequest, PlatformSettings


def record_sale(booking):
    """
    Record SALE and PLATFORM_FEE ledger rows for a confirmed booking.
    Idempotent via get_or_create + DB unique constraints on (booking, transaction_type).
    """
    organizer = booking.event.organizer
    total = booking.total_amount
    settings_obj = PlatformSettings.get_solo()
    fee_percent = settings_obj.platform_fee_percent
    fee = (total * fee_percent / Decimal("100")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    with transaction.atomic():
        FinancialTransaction.objects.get_or_create(
            booking=booking,
            transaction_type=FinancialTransaction.TransactionType.SALE,
            defaults={
                "organizer": organizer,
                "amount": total,
                "description": f"Sale for booking {booking.booking_reference}",
            },
        )
        FinancialTransaction.objects.get_or_create(
            booking=booking,
            transaction_type=FinancialTransaction.TransactionType.PLATFORM_FEE,
            defaults={
                "organizer": organizer,
                "amount": fee,
                "description": f"Platform fee ({fee_percent}%) for {booking.booking_reference}",
            },
        )


def get_organizer_balance_summary(organizer):
    """
    Derive all financial totals from FinancialTransaction and pending PayoutRequest.
    """
    tx_qs = FinancialTransaction.objects.filter(organizer=organizer)
    agg = tx_qs.values("transaction_type").annotate(total=Sum("amount"))
    totals = {row["transaction_type"]: row["total"] or Decimal("0.00") for row in agg}

    gross = totals.get(FinancialTransaction.TransactionType.SALE, Decimal("0.00"))
    fees = totals.get(FinancialTransaction.TransactionType.PLATFORM_FEE, Decimal("0.00"))
    approved_payouts = totals.get(FinancialTransaction.TransactionType.PAYOUT, Decimal("0.00"))

    pending_payouts = (
        PayoutRequest.objects.filter(
            organizer=organizer,
            status=PayoutRequest.Status.PENDING,
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )

    net = gross - fees
    available = net - approved_payouts - pending_payouts

    return {
        "gross": gross,
        "fees": fees,
        "net": net,
        "approved_payouts": approved_payouts,
        "pending_payouts": pending_payouts,
        "available": available,
    }
