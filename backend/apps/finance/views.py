from decimal import Decimal
from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.http import Http404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import OrganizerProfile
from apps.common.permissions import IsAdminRole, IsApprovedOrganizer
from apps.events.models import Event
from apps.finance.models import FinancialTransaction, PayoutAccount, PayoutRequest, PlatformSettings
from apps.finance.serializers import (
    AdminPayoutActionSerializer,
    CreatePayoutRequestSerializer,
    OrganizerBalanceSerializer,
    PayoutAccountSerializer,
    PayoutRequestSerializer,
    PlatformSettingsSerializer,
)
from apps.finance.services import (
    approve_payout_request,
    create_payout_request,
    get_organizer_balance_summary,
    reject_payout_request,
)
from apps.sales.models import Booking, BookingItem

User = get_user_model()


class OrganizerBalanceView(APIView):
    permission_classes = [IsApprovedOrganizer]

    @extend_schema(responses={200: OrganizerBalanceSerializer})
    def get(self, request):
        summary = get_organizer_balance_summary(request.user)
        return Response(OrganizerBalanceSerializer(summary).data)


class OrganizerPayoutAccountViewSet(viewsets.ModelViewSet):
    permission_classes = [IsApprovedOrganizer]
    serializer_class = PayoutAccountSerializer
    pagination_class = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return PayoutAccount.objects.none()
        return PayoutAccount.objects.filter(organizer=self.request.user)

    def perform_create(self, serializer):
        is_default = serializer.validated_data.get("is_default", False)
        if is_default:
            PayoutAccount.objects.filter(organizer=self.request.user, is_default=True).update(is_default=False)
        serializer.save(organizer=self.request.user)


class OrganizerPayoutListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsApprovedOrganizer]
    serializer_class = PayoutRequestSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return PayoutRequest.objects.none()
        return PayoutRequest.objects.select_related(
            "organizer", "organizer__organizer_profile", "payout_account"
        ).filter(organizer=self.request.user)

    @extend_schema(request=CreatePayoutRequestSerializer, responses={201: PayoutRequestSerializer})
    def create(self, request, *args, **kwargs):
        serializer = CreatePayoutRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        account = generics.get_object_or_404(
            PayoutAccount.objects.filter(organizer=request.user),
            pk=serializer.validated_data["payout_account"],
        )
        payout = create_payout_request(
            organizer=request.user,
            payout_account=account,
            amount=serializer.validated_data["amount"],
        )
        return Response(PayoutRequestSerializer(payout).data, status=status.HTTP_201_CREATED)


class AdminPayoutViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = PayoutRequestSerializer
    filterset_fields = ["status"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return PayoutRequest.objects.none()
        return PayoutRequest.objects.select_related(
            "organizer", "organizer__organizer_profile", "payout_account"
        ).all()

    @extend_schema(request=AdminPayoutActionSerializer, responses={200: PayoutRequestSerializer})
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        serializer = AdminPayoutActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payout = approve_payout_request(
            payout_id=pk,
            admin_user=request.user,
            admin_notes=serializer.validated_data.get("admin_notes", ""),
        )
        if payout is None:
            raise Http404("Payout request not found.")
        return Response(PayoutRequestSerializer(payout).data)

    @extend_schema(request=AdminPayoutActionSerializer, responses={200: PayoutRequestSerializer})
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        serializer = AdminPayoutActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payout = reject_payout_request(
            payout_id=pk,
            admin_user=request.user,
            admin_notes=serializer.validated_data.get("admin_notes", ""),
        )
        if payout is None:
            raise Http404("Payout request not found.")
        return Response(PayoutRequestSerializer(payout).data)


class AdminSettingsView(APIView):
    permission_classes = [IsAdminRole]

    @extend_schema(responses={200: PlatformSettingsSerializer})
    def get(self, request):
        settings_obj = PlatformSettings.get_solo()
        return Response(PlatformSettingsSerializer(settings_obj).data)

    @extend_schema(request=PlatformSettingsSerializer, responses={200: PlatformSettingsSerializer})
    def patch(self, request):
        settings_obj = PlatformSettings.get_solo()
        serializer = PlatformSettingsSerializer(settings_obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(updated_by=request.user)
        return Response(serializer.data)


class DashboardView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        user = request.user
        if user.role == User.Role.ADMIN:
            total_organizers = OrganizerProfile.objects.count()
            total_events = Event.objects.count()
            confirmed_bookings = Booking.objects.filter(status=Booking.Status.CONFIRMED)
            tickets_sold = (
                BookingItem.objects.filter(booking__status=Booking.Status.CONFIRMED).aggregate(
                    total=Sum("quantity")
                )["total"]
                or 0
            )
            online_sales = confirmed_bookings.filter(source=Booking.Source.ONLINE).count()
            pos_sales = confirmed_bookings.filter(source=Booking.Source.POS).count()

            tx_agg = FinancialTransaction.objects.values("transaction_type").annotate(total=Sum("amount"))
            tx_map = {row["transaction_type"]: row["total"] or Decimal("0.00") for row in tx_agg}

            pending_payouts = (
                PayoutRequest.objects.filter(status=PayoutRequest.Status.PENDING).aggregate(
                    total=Sum("amount")
                )["total"]
                or Decimal("0.00")
            )
            approved_payouts = (
                PayoutRequest.objects.filter(status=PayoutRequest.Status.APPROVED).aggregate(
                    total=Sum("amount")
                )["total"]
                or Decimal("0.00")
            )
            rejected_payouts = (
                PayoutRequest.objects.filter(status=PayoutRequest.Status.REJECTED).aggregate(
                    total=Sum("amount")
                )["total"]
                or Decimal("0.00")
            )

            return Response(
                {
                    "role": "admin",
                    "total_organizers": total_organizers,
                    "total_events": total_events,
                    "tickets_sold": tickets_sold,
                    "online_sales": online_sales,
                    "pos_sales": pos_sales,
                    "total_revenue": str(tx_map.get(FinancialTransaction.TransactionType.SALE, Decimal("0.00"))),
                    "total_fees": str(tx_map.get(FinancialTransaction.TransactionType.PLATFORM_FEE, Decimal("0.00"))),
                    "pending_payouts": str(pending_payouts),
                    "approved_payouts": str(approved_payouts),
                    "rejected_payouts": str(rejected_payouts),
                }
            )

        if user.role == User.Role.ORGANIZER:
            profile = getattr(user, "organizer_profile", None)
            if not profile or profile.status != OrganizerProfile.Status.APPROVED:
                return Response(
                    {"error": {"code": "forbidden", "message": "Your organizer account is not approved yet.", "details": {}}},
                    status=status.HTTP_403_FORBIDDEN,
                )
            total_events = Event.objects.filter(organizer=user).count()
            confirmed_bookings = Booking.objects.filter(
                event__organizer=user, status=Booking.Status.CONFIRMED
            )
            tickets_sold = (
                BookingItem.objects.filter(
                    booking__event__organizer=user,
                    booking__status=Booking.Status.CONFIRMED,
                ).aggregate(total=Sum("quantity"))["total"]
                or 0
            )
            online_sales = confirmed_bookings.filter(source=Booking.Source.ONLINE).count()
            pos_sales = confirmed_bookings.filter(source=Booking.Source.POS).count()
            balance = get_organizer_balance_summary(user)

            return Response(
                {
                    "role": "organizer",
                    "total_events": total_events,
                    "tickets_sold": tickets_sold,
                    "online_sales": online_sales,
                    "pos_sales": pos_sales,
                    "gross_revenue": str(balance["gross"]),
                    "platform_fees": str(balance["fees"]),
                    "net_payable": str(balance["net"]),
                    "pending_payouts": str(balance["pending_payouts"]),
                    "approved_payouts": str(balance["approved_payouts"]),
                    "available_balance": str(balance["available"]),
                }
            )

        return Response(
            {"error": {"code": "forbidden", "message": "Dashboard is available to admins and approved organizers.", "details": {}}},
            status=status.HTTP_403_FORBIDDEN,
        )
