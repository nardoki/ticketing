from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts.views import (
    AdminOrganizerViewSet,
    LoginView,
    LogoutView,
    MeView,
    OrganizerStaffViewSet,
    RegisterAttendeeView,
    RegisterOrganizerView,
)

router = DefaultRouter()
router.register("admin/organizers", AdminOrganizerViewSet, basename="admin-organizers")
router.register("organizer/staff", OrganizerStaffViewSet, basename="organizer-staff")

urlpatterns = [
    path("auth/register/", RegisterAttendeeView.as_view(), name="auth-register"),
    path("auth/register-organizer/", RegisterOrganizerView.as_view(), name="auth-register-organizer"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="auth-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("", include(router.urls)),
]
