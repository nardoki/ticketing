from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.common.exceptions import ConflictError
from apps.common.permissions import IsApprovedOrganizer
from apps.events.filters import EventFilter
from apps.events.models import Event, TicketType
from apps.events.serializers import EventSerializer, TicketTypeSerializer


class EventViewSet(viewsets.ModelViewSet):
    serializer_class = EventSerializer
    filterset_class = EventFilter
    search_fields = ["title", "venue", "category"]
    ordering_fields = ["start_time", "created_at", "title"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        return [IsApprovedOrganizer()]

    def get_queryset(self):
        user = self.request.user
        base = Event.objects.select_related("organizer", "organizer__organizer_profile").prefetch_related("ticket_types")

        if self.action == "list":
            mine = self.request.query_params.get("mine", "").lower() == "true"
            all_events = self.request.query_params.get("all", "").lower() == "true"
            if mine and user.is_authenticated and user.role == "organizer":
                return base.filter(organizer=user)
            if all_events and user.is_authenticated and user.role == "admin":
                return base.all()
            return base.filter(status=Event.Status.PUBLISHED)

        if self.action == "retrieve":
            if user.is_authenticated and user.role == "admin":
                return base.all()
            if user.is_authenticated and user.role == "organizer":
                return base.filter(Q(status=Event.Status.PUBLISHED) | Q(organizer=user))
            return base.filter(status=Event.Status.PUBLISHED)

        # Write actions (partial_update, update, destroy, publish, cancel) are scoped to owner
        if user.is_authenticated and user.role == "organizer":
            return base.filter(organizer=user)
        return base.none()

    def perform_create(self, serializer):
        serializer.save(organizer=self.request.user, status=Event.Status.DRAFT)

    def update(self, request, *args, **kwargs):
        event = self.get_object()
        if event.status == Event.Status.CANCELLED:
            raise ConflictError("Cancelled events cannot be edited.")
        return super().update(request, *args, **kwargs)

    @extend_schema(request=None, responses={200: EventSerializer})
    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        event = self.get_object()
        if event.status == Event.Status.CANCELLED:
            raise ConflictError("Cancelled events cannot be published.")
        if event.status == Event.Status.PUBLISHED:
            raise ConflictError("Event is already published.")
        event.status = Event.Status.PUBLISHED
        event.save(update_fields=["status", "updated_at"])
        return Response(EventSerializer(event, context={"request": request}).data)

    @extend_schema(request=None, responses={200: EventSerializer})
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        event = self.get_object()
        if event.status == Event.Status.CANCELLED:
            raise ConflictError("Event is already cancelled.")
        event.status = Event.Status.CANCELLED
        event.save(update_fields=["status", "updated_at"])
        return Response(EventSerializer(event, context={"request": request}).data)


class EventTicketTypeListCreateView(generics.ListCreateAPIView):
    serializer_class = TicketTypeSerializer
    pagination_class = None

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsApprovedOrganizer()]

    def _get_visible_event(self):
        user = self.request.user
        qs = Event.objects.all()
        if self.request.method == "GET":
            if user.is_authenticated and user.role == "admin":
                return generics.get_object_or_404(qs, pk=self.kwargs["event_id"])
            if user.is_authenticated and user.role == "organizer":
                return generics.get_object_or_404(
                    qs.filter(Q(status=Event.Status.PUBLISHED) | Q(organizer=user)),
                    pk=self.kwargs["event_id"],
                )
            return generics.get_object_or_404(
                qs.filter(status=Event.Status.PUBLISHED),
                pk=self.kwargs["event_id"],
            )
        return generics.get_object_or_404(qs.filter(organizer=user), pk=self.kwargs["event_id"])

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return TicketType.objects.none()
        event = self._get_visible_event()
        return TicketType.objects.filter(event=event)

    def perform_create(self, serializer):
        event = self._get_visible_event()
        if event.status == Event.Status.CANCELLED:
            raise ConflictError("Cannot add ticket types to a cancelled event.")
        serializer.save(event=event)


class TicketTypeDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = TicketTypeSerializer
    permission_classes = [IsApprovedOrganizer]

    def get_queryset(self):
        return TicketType.objects.select_related("event").filter(event__organizer=self.request.user)

    def perform_update(self, serializer):
        if serializer.instance.event.status == Event.Status.CANCELLED:
            raise ConflictError("Cannot edit ticket types of a cancelled event.")
        serializer.save()
