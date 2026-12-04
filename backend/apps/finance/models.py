from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import Q


class PlatformSettings(models.Model):
    platform_fee_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("5.00"),
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="platform_settings_updates",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Platform settings"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return f"Platform Fee: {self.platform_fee_percent}%"


class PayoutAccount(models.Model):
    class AccountType(models.TextChoices):
        BANK = "bank", "Bank Transfer"
        MOBILE_MONEY = "mobile_money", "Mobile Money"

    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payout_accounts",
    )
    account_type = models.CharField(
        max_length=30,
        choices=AccountType.choices,
        default=AccountType.BANK,
    )
    bank_or_provider = models.CharField(max_length=150)
    account_name = models.CharField(max_length=150)
    account_number = models.CharField(max_length=100)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_default", "-created_at"]

    def __str__(self):
        return f"{self.bank_or_provider} - {self.account_number}"


class PayoutRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payout_requests",
    )
    payout_account = models.ForeignKey(
        PayoutAccount,
        on_delete=models.PROTECT,
        related_name="payout_requests",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    admin_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_payouts",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal("0.00")),
                name="payout_request_amount_gt_0",
            ),
        ]

    def __str__(self):
        return f"Payout {self.id} - {self.organizer.email} - {self.amount} ({self.status})"


class FinancialTransaction(models.Model):
    class TransactionType(models.TextChoices):
        SALE = "SALE", "Sale"
        PLATFORM_FEE = "PLATFORM_FEE", "Platform Fee"
        PAYOUT = "PAYOUT", "Payout"

    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="financial_transactions",
    )
    transaction_type = models.CharField(
        max_length=20,
        choices=TransactionType.choices,
        db_index=True,
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    booking = models.ForeignKey(
        "sales.Booking",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="financial_transactions",
    )
    payout_request = models.ForeignKey(
        PayoutRequest,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="financial_transactions",
    )
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["booking", "transaction_type"],
                condition=Q(booking__isnull=False),
                name="unique_booking_tx_type",
            ),
            models.UniqueConstraint(
                fields=["payout_request", "transaction_type"],
                condition=Q(payout_request__isnull=False),
                name="unique_payout_tx_type",
            ),
        ]

    def __str__(self):
        return f"{self.transaction_type} {self.amount} ({self.organizer.email})"
