from datetime import timedelta
from decimal import Decimal
import pytest
from django.utils import timezone
from rest_framework import status

from apps.events.models import Event, TicketType


@pytest.mark.django_db
def test_event_visibility_and_cross_organizer_404(api_client, organizer_user, other_organizer, attendee_user):
    now = timezone.now()
    draft = Event.objects.create(
        organizer=organizer_user,
        title="Secret Draft",
        category="Tech",
        venue="Room 1",
        start_time=now + timedelta(days=2),
        end_time=now + timedelta(days=2, hours=2),
        status=Event.Status.DRAFT,
    )

    # Attendee cannot see draft -> 404
    api_client.force_authenticate(user=attendee_user)
    assert api_client.get(f"/api/events/{draft.id}/").status_code == status.HTTP_404_NOT_FOUND

    # Other organizer cannot see or edit draft -> 404
    api_client.force_authenticate(user=other_organizer)
    assert api_client.get(f"/api/events/{draft.id}/").status_code == status.HTTP_404_NOT_FOUND
    assert api_client.post(f"/api/events/{draft.id}/publish/").status_code == status.HTTP_404_NOT_FOUND

    # Owner can publish, then cancel, then cannot re-publish
    api_client.force_authenticate(user=organizer_user)
    assert api_client.post(f"/api/events/{draft.id}/publish/").status_code == status.HTTP_200_OK
    assert api_client.post(f"/api/events/{draft.id}/cancel/").status_code == status.HTTP_200_OK
    assert api_client.post(f"/api/events/{draft.id}/publish/").status_code == status.HTTP_409_CONFLICT


@pytest.mark.django_db
def test_ticket_type_cannot_reduce_below_sold_count(api_client, organizer_user, published_event):
    tt = published_event.ticket_types.first()
    tt.sold_count = 5
    tt.save()

    api_client.force_authenticate(user=organizer_user)
    res = api_client.patch(
        f"/api/ticket-types/{tt.id}/",
        {"total_quantity": 3},
        format="json",
    )
    assert res.status_code == status.HTTP_400_BAD_REQUEST
