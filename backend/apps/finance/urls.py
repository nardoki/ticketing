from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.finance.views import (
    AdminPayoutViewSet,
    AdminSettingsView,
    DashboardView,
    OrganizerBalanceView,
    OrganizerPayoutAccountViewSet,
    OrganizerPayoutListCreateView,
)

router = DefaultRouter()
router.register("organizer/payout-accounts", OrganizerPayoutAccountViewSet, basename="organizer-payout-accounts")
router.register("admin/payouts", AdminPayoutViewSet, basename="admin-payouts")

urlpatterns = [
    path("", include(router.urls)),
    path("organizer/balance/", OrganizerBalanceView.as_view(), name="organizer-balance"),
    path("organizer/payouts/", OrganizerPayoutListCreateView.as_view(), name="organizer-payouts"),
    path("admin/settings/", AdminSettingsView.as_view(), name="admin-settings"),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
]
