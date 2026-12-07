from datetime import timedelta
from decimal import Decimal
import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import OrganizerProfile
from apps.events.models import Event, TicketType

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def make_user(db):
    def _make(email, role="attendee", password="Password123!", full_name="Test User", created_by=None):
        return User.objects.create_user(
            email=email,
            password=password,
            full_name=full_name,
            role=role,
            created_by=created_by,
        )
    return _make


@pytest.fixture
def admin_user(make_user):
    return make_user("admin@test.com", role=User.Role.ADMIN, full_name="Admin")


@pytest.fixture
def organizer_user(make_user, admin_user):
    user = make_user("org1@test.com", role=User.Role.ORGANIZER, full_name="Org One")
    OrganizerProfile.objects.create(
        user=user,
        organization_name="Org One Events",
        status=OrganizerProfile.Status.APPROVED,
        reviewed_by=admin_user,
    )
    return user


@pytest.fixture
def other_organizer(make_user, admin_user):
    user = make_user("org2@test.com", role=User.Role.ORGANIZER, full_name="Org Two")
    OrganizerProfile.objects.create(
        user=user,
        organization_name="Org Two Events",
        status=OrganizerProfile.Status.APPROVED,
        reviewed_by=admin_user,
    )
    return user


@pytest.fixture
def attendee_user(make_user):
    return make_user("att1@test.com", role=User.Role.ATTENDEE, full_name="Attendee One")


@pytest.fixture
def published_event(organizer_user):
    now = timezone.now()
    event = Event.objects.create(
        organizer=organizer_user,
        title="Test Concert",
        category="Music",
        venue="Main Hall",
        start_time=now + timedelta(days=5),
        end_time=now + timedelta(days=5, hours=3),
        status=Event.Status.PUBLISHED,
    )
    TicketType.objects.create(
        event=event,
        name="Standard",
        price=Decimal("100.00"),
        total_quantity=10,
        max_per_purchase=5,
        sale_start=now - timedelta(hours=1),
        sale_end=now + timedelta(days=4),
    )
    return event
