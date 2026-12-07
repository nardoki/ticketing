import pytest
from django.contrib.auth import get_user_model
from rest_framework import status

from apps.accounts.models import OrganizerProfile

User = get_user_model()


@pytest.mark.django_db
def test_register_login_and_me(api_client):
    res = api_client.post(
        "/api/auth/register/",
        {"email": "new@test.com", "password": "Password123!", "full_name": "New User"},
        format="json",
    )
    assert res.status_code == status.HTTP_201_CREATED
    assert res.data["role"] == "attendee"

    login_res = api_client.post(
        "/api/auth/login/",
        {"email": "new@test.com", "password": "Password123!"},
        format="json",
    )
    assert login_res.status_code == status.HTTP_200_OK
    access = login_res.data["access"]

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    me_res = api_client.get("/api/auth/me/")
    assert me_res.status_code == status.HTTP_200_OK
    assert me_res.data["email"] == "new@test.com"


@pytest.mark.django_db
def test_pending_organizer_blocked_until_approved(api_client, admin_user):
    reg = api_client.post(
        "/api/auth/register-organizer/",
        {
            "email": "pend@test.com",
            "password": "Password123!",
            "full_name": "Pend Org",
            "organization_name": "Pending Co",
        },
        format="json",
    )
    assert reg.status_code == status.HTTP_201_CREATED

    pend_user = User.objects.get(email="pend@test.com")
    api_client.force_authenticate(user=pend_user)
    ev_res = api_client.post(
        "/api/events/",
        {
            "title": "Blocked",
            "category": "Tech",
            "venue": "Hall",
            "start_time": "2027-01-01T10:00:00Z",
            "end_time": "2027-01-01T12:00:00Z",
        },
        format="json",
    )
    assert ev_res.status_code == status.HTTP_403_FORBIDDEN
    assert "error" in ev_res.data

    profile = OrganizerProfile.objects.get(user=pend_user)
    api_client.force_authenticate(user=admin_user)
    app_res = api_client.post(f"/api/admin/organizers/{profile.id}/approve/")
    assert app_res.status_code == status.HTTP_200_OK
    assert app_res.data["status"] == "approved"

    # Repeat approve rejected with 409
    repeat_res = api_client.post(f"/api/admin/organizers/{profile.id}/approve/")
    assert repeat_res.status_code == status.HTTP_409_CONFLICT

    pend_user.refresh_from_db()
    api_client.force_authenticate(user=pend_user)
    ev_res2 = api_client.post(
        "/api/events/",
        {
            "title": "Allowed",
            "category": "Tech",
            "venue": "Hall",
            "start_time": "2027-01-01T10:00:00Z",
            "end_time": "2027-01-01T12:00:00Z",
        },
        format="json",
    )
    assert ev_res2.status_code == status.HTTP_201_CREATED


@pytest.mark.django_db
def test_cross_organizer_staff_assignment_returns_404(api_client, organizer_user, other_organizer, published_event):
    api_client.force_authenticate(user=other_organizer)
    staff_res = api_client.post(
        "/api/organizer/staff/",
        {
            "email": "pos_other@test.com",
            "full_name": "Other POS",
            "role": "pos",
            "password": "Password123!",
        },
        format="json",
    )
    assert staff_res.status_code == status.HTTP_201_CREATED
    staff_id = staff_res.data["id"]

    assign_res = api_client.post(
        f"/api/organizer/staff/{staff_id}/assign/",
        {"event_ids": [published_event.id]},
        format="json",
    )
    assert assign_res.status_code == status.HTTP_404_NOT_FOUND
