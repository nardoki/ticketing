from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.events.views import (
    EventTicketTypeListCreateView,
    EventViewSet,
    TicketTypeDetailView,
)

router = DefaultRouter()
router.register("events", EventViewSet, basename="events")

urlpatterns = [
    path("", include(router.urls)),
    path("events/<int:event_id>/ticket-types/", EventTicketTypeListCreateView.as_view(), name="event-ticket-types"),
    path("ticket-types/<int:pk>/", TicketTypeDetailView.as_view(), name="ticket-type-detail"),
]
