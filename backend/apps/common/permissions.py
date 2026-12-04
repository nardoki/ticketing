from rest_framework.permissions import BasePermission


class IsAdminRole(BasePermission):
    message = "Admin role required."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == "admin"
        )


class IsApprovedOrganizer(BasePermission):
    message = "Approved organizer account required."

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.user.role != "organizer":
            return False
        profile = getattr(request.user, "organizer_profile", None)
        if profile is None or profile.status != "approved":
            self.message = "Your organizer account is not approved yet."
            return False
        return True


class IsAttendee(BasePermission):
    message = "Attendee role required."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == "attendee"
        )


class IsPOS(BasePermission):
    message = "POS staff role required."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == "pos"
        )


class IsScanner(BasePermission):
    message = "Scanner staff role required."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == "scanner"
        )
