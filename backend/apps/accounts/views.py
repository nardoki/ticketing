from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import OrganizerProfile
from apps.accounts.serializers import (
    AdminOrganizerSerializer,
    LoginSerializer,
    LogoutSerializer,
    MeUpdateSerializer,
    RegisterAttendeeSerializer,
    RegisterOrganizerSerializer,
    RejectOrganizerSerializer,
    StaffAssignEventsSerializer,
    StaffCreateSerializer,
    StaffSerializer,
    UserSerializer,
)
from apps.common.exceptions import ConflictError
from apps.common.permissions import IsAdminRole, IsApprovedOrganizer
from apps.events.models import Event, StaffAssignment

User = get_user_model()


class RegisterAttendeeView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    serializer_class = RegisterAttendeeSerializer

    @extend_schema(responses={201: UserSerializer})
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class RegisterOrganizerView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    serializer_class = RegisterOrganizerSerializer

    @extend_schema(responses={201: UserSerializer})
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=LoginSerializer, responses={200: UserSerializer})
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            raise AuthenticationFailed("Invalid email or password.")
        data = serializer.validated_data
        return Response(
            {
                "access": data["access"],
                "refresh": data["refresh"],
                "user": UserSerializer(data["user"]).data,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=LogoutSerializer, responses={204: None})
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            token.blacklist()
        except TokenError:
            return Response(
                {"error": {"code": "invalid_token", "message": "Invalid or expired refresh token.", "details": {}}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: UserSerializer})
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    @extend_schema(request=MeUpdateSerializer, responses={200: UserSerializer})
    def patch(self, request):
        serializer = MeUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data)


class AdminOrganizerViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = AdminOrganizerSerializer
    filterset_fields = ["status"]

    def get_queryset(self):
        return OrganizerProfile.objects.select_related("user").all()

    @extend_schema(request=None, responses={200: AdminOrganizerSerializer})
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        with transaction.atomic():
            profile = generics.get_object_or_404(
                OrganizerProfile.objects.select_for_update().select_related("user"),
                pk=pk,
            )
            if profile.status != OrganizerProfile.Status.PENDING:
                raise ConflictError("Organizer application has already been reviewed.")
            profile.status = OrganizerProfile.Status.APPROVED
            profile.reviewed_by = request.user
            profile.reviewed_at = timezone.now()
            profile.rejection_reason = ""
            profile.save(update_fields=["status", "reviewed_by", "reviewed_at", "rejection_reason", "updated_at"])
        return Response(AdminOrganizerSerializer(profile).data)

    @extend_schema(request=RejectOrganizerSerializer, responses={200: AdminOrganizerSerializer})
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        serializer = RejectOrganizerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            profile = generics.get_object_or_404(
                OrganizerProfile.objects.select_for_update().select_related("user"),
                pk=pk,
            )
            if profile.status != OrganizerProfile.Status.PENDING:
                raise ConflictError("Organizer application has already been reviewed.")
            profile.status = OrganizerProfile.Status.REJECTED
            profile.reviewed_by = request.user
            profile.reviewed_at = timezone.now()
            profile.rejection_reason = serializer.validated_data.get("rejection_reason", "")
            profile.save(update_fields=["status", "reviewed_by", "reviewed_at", "rejection_reason", "updated_at"])
        return Response(AdminOrganizerSerializer(profile).data)


class OrganizerStaffViewSet(viewsets.ModelViewSet):
    permission_classes = [IsApprovedOrganizer]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return User.objects.none()
        return User.objects.filter(
            created_by=self.request.user,
            role__in=[User.Role.POS, User.Role.SCANNER],
        ).prefetch_related("event_assignments")

    def get_serializer_class(self):
        if self.action == "create":
            return StaffCreateSerializer
        return StaffSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        staff = serializer.save()
        return Response(StaffSerializer(staff).data, status=status.HTTP_201_CREATED)

    def destroy(self, request, *args, **kwargs):
        staff = self.get_object()
        staff.is_active = False
        staff.save(update_fields=["is_active"])
        return Response(StaffSerializer(staff).data, status=status.HTTP_200_OK)

    @extend_schema(request=StaffAssignEventsSerializer, responses={200: StaffSerializer})
    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        staff = self.get_object()
        serializer = StaffAssignEventsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event_ids = set(serializer.validated_data["event_ids"])
        owned_events = list(Event.objects.filter(id__in=event_ids, organizer=request.user))
        if len(owned_events) != len(event_ids):
            return Response(
                {"error": {"code": "not_found", "message": "One or more events were not found.", "details": {}}},
                status=status.HTTP_404_NOT_FOUND,
            )
        for ev in owned_events:
            StaffAssignment.objects.get_or_create(
                event=ev,
                staff=staff,
                defaults={"assigned_by": request.user},
            )
        return Response(StaffSerializer(staff).data)

    @extend_schema(request=StaffAssignEventsSerializer, responses={200: StaffSerializer})
    @action(detail=True, methods=["post"])
    def unassign(self, request, pk=None):
        staff = self.get_object()
        serializer = StaffAssignEventsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event_ids = set(serializer.validated_data["event_ids"])
        StaffAssignment.objects.filter(
            staff=staff,
            event_id__in=event_ids,
            event__organizer=request.user,
        ).delete()
        return Response(StaffSerializer(staff).data)
