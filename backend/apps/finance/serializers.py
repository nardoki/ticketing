from decimal import Decimal
from rest_framework import serializers

from apps.finance.models import PayoutAccount, PayoutRequest, PlatformSettings


class OrganizerBalanceSerializer(serializers.Serializer):
    gross = serializers.DecimalField(max_digits=12, decimal_places=2)
    fees = serializers.DecimalField(max_digits=12, decimal_places=2)
    net = serializers.DecimalField(max_digits=12, decimal_places=2)
    approved_payouts = serializers.DecimalField(max_digits=12, decimal_places=2)
    pending_payouts = serializers.DecimalField(max_digits=12, decimal_places=2)
    available = serializers.DecimalField(max_digits=12, decimal_places=2)


class PayoutAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = PayoutAccount
        fields = [
            "id",
            "account_type",
            "bank_or_provider",
            "account_name",
            "account_number",
            "is_default",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class CreatePayoutRequestSerializer(serializers.Serializer):
    payout_account = serializers.IntegerField(min_value=1)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)

    def validate_amount(self, value):
        if value <= Decimal("0.00"):
            raise serializers.ValidationError("Amount must be greater than 0.")
        return value


class PayoutRequestSerializer(serializers.ModelSerializer):
    organizer_email = serializers.EmailField(source="organizer.email", read_only=True)
    organization_name = serializers.SerializerMethodField()
    payout_account_detail = PayoutAccountSerializer(source="payout_account", read_only=True)

    class Meta:
        model = PayoutRequest
        fields = [
            "id",
            "organizer",
            "organizer_email",
            "organization_name",
            "payout_account",
            "payout_account_detail",
            "amount",
            "status",
            "admin_notes",
            "reviewed_by",
            "reviewed_at",
            "created_at",
            "updated_at",
        ]

    def get_organization_name(self, obj) -> str:
        profile = getattr(obj.organizer, "organizer_profile", None)
        return profile.organization_name if profile else obj.organizer.full_name


class AdminPayoutActionSerializer(serializers.Serializer):
    admin_notes = serializers.CharField(required=False, allow_blank=True, default="")


class PlatformSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlatformSettings
        fields = ["platform_fee_percent", "updated_at"]
        read_only_fields = ["updated_at"]

    def validate_platform_fee_percent(self, value):
        if value < Decimal("0.00") or value > Decimal("100.00"):
            raise serializers.ValidationError("platform_fee_percent must be between 0 and 100.")
        return value
