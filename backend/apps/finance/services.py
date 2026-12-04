from decimal import Decimal, ROUND_HALF_UP
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.common.exceptions import ConflictError
from apps.finance.models import FinancialTransaction, PayoutAccount, PayoutRequest, PlatformSettings

User = get_user_model()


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


def create_payout_request(*, organizer, payout_account: PayoutAccount, amount: Decimal) -> PayoutRequest:
    with transaction.atomic():
        # Lock organizer user row to serialize concurrent payout requests
        User.objects.select_for_update().get(pk=organizer.pk)
        summary = get_organizer_balance_summary(organizer)
        if amount > summary["available"]:
            raise ConflictError(
                f"Requested amount ({amount}) exceeds available balance ({summary['available']})."
            )
        payout = PayoutRequest.objects.create(
            organizer=organizer,
            payout_account=payout_account,
            amount=amount,
            status=PayoutRequest.Status.PENDING,
        )
    return payout


def approve_payout_request(*, payout_id: int, admin_user, admin_notes: str = "") -> PayoutRequest:
    with transaction.atomic():
        payout = (
            PayoutRequest.objects.select_for_update()
            .select_related("organizer", "payout_account")
            .filter(pk=payout_id)
            .first()
        )
        if payout is None:
            return None
        if payout.status != PayoutRequest.Status.PENDING:
            raise ConflictError("Payout request has already been reviewed.")

        payout.status = PayoutRequest.Status.APPROVED
        payout.admin_notes = admin_notes
        payout.reviewed_by = admin_user
        payout.reviewed_at = timezone.now()
        payout.save(
            update_fields=["status", "admin_notes", "reviewed_by", "reviewed_at", "updated_at"]
        )

        FinancialTransaction.objects.get_or_create(
            payout_request=payout,
            transaction_type=FinancialTransaction.TransactionType.PAYOUT,
            defaults={
                "organizer": payout.organizer,
                "amount": payout.amount,
                "description": f"Payout #{payout.id} approved",
            },
        )
    return payout


def reject_payout_request(*, payout_id: int, admin_user, admin_notes: str = "") -> PayoutRequest:
    with transaction.atomic():
        payout = (
            PayoutRequest.objects.select_for_update()
            .select_related("organizer", "payout_account")
            .filter(pk=payout_id)
            .first()
        )
        if payout is None:
            return None
        if payout.status != PayoutRequest.Status.PENDING:
            raise ConflictError("Payout request has already been reviewed.")

        payout.status = PayoutRequest.Status.REJECTED
        payout.admin_notes = admin_notes
        payout.reviewed_by = admin_user
        payout.reviewed_at = timezone.now()
        payout.save(
            update_fields=["status", "admin_notes", "reviewed_by", "reviewed_at", "updated_at"]
        )
    return payout
