from django.contrib.auth import authenticate, get_user_model
from django.db import transaction
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import OrganizerProfile

User = get_user_model()


class OrganizerProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrganizerProfile
        fields = [
            "id",
            "organization_name",
            "description",
            "phone",
            "status",
            "rejection_reason",
            "reviewed_at",
            "created_at",
        ]
        read_only_fields = ["id", "status", "rejection_reason", "reviewed_at", "created_at"]


class UserSerializer(serializers.ModelSerializer):
    organizer_profile = OrganizerProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "phone",
            "role",
            "is_active",
            "date_joined",
            "organizer_profile",
        ]
        read_only_fields = ["id", "email", "role", "is_active", "date_joined", "organizer_profile"]


class RegisterAttendeeSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "phone", "password"]
        read_only_fields = ["id"]

    def create(self, validated_data):
        return User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            full_name=validated_data["full_name"],
            phone=validated_data.get("phone", ""),
            role=User.Role.ATTENDEE,
        )


class RegisterOrganizerSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    full_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")
    organization_name = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_email(self, value):
        normalized = User.objects.normalize_email(value)
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return normalized

    def create(self, validated_data):
        with transaction.atomic():
            user = User.objects.create_user(
                email=validated_data["email"],
                password=validated_data["password"],
                full_name=validated_data["full_name"],
                phone=validated_data.get("phone", ""),
                role=User.Role.ORGANIZER,
            )
            OrganizerProfile.objects.create(
                user=user,
                organization_name=validated_data["organization_name"],
                description=validated_data.get("description", ""),
                phone=validated_data.get("phone", ""),
                status=OrganizerProfile.Status.PENDING,
            )
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        email = attrs.get("email", "").strip().lower()
        password = attrs.get("password", "")
        user = authenticate(email=email, password=password)
        if user is None:
            raise serializers.ValidationError("Invalid email or password.")
        if not user.is_active:
            raise serializers.ValidationError("This account is deactivated.")
        refresh = RefreshToken.for_user(user)
        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": user,
        }


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class MeUpdateSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(max_length=255, required=False)
    description = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ["full_name", "phone", "organization_name", "description"]

    def update(self, instance, validated_data):
        org_name = validated_data.pop("organization_name", None)
        description = validated_data.pop("description", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if instance.role == User.Role.ORGANIZER and hasattr(instance, "organizer_profile"):
            profile = instance.organizer_profile
            changed = False
            if org_name is not None:
                profile.organization_name = org_name
                changed = True
            if description is not None:
                profile.description = description
                changed = True
            if changed:
                profile.save()
        return instance


class AdminOrganizerSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source="user.id", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    user_phone = serializers.CharField(source="user.phone", read_only=True)

    class Meta:
        model = OrganizerProfile
        fields = [
            "id",
            "user_id",
            "email",
            "full_name",
            "user_phone",
            "organization_name",
            "description",
            "phone",
            "status",
            "rejection_reason",
            "reviewed_at",
            "created_at",
        ]


class RejectOrganizerSerializer(serializers.Serializer):
    rejection_reason = serializers.CharField(required=False, allow_blank=True, default="")


class StaffCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    role = serializers.ChoiceField(choices=[User.Role.POS, User.Role.SCANNER])

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "phone", "role", "password", "is_active"]
        read_only_fields = ["id", "is_active"]

    def create(self, validated_data):
        organizer = self.context["request"].user
        return User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            full_name=validated_data["full_name"],
            phone=validated_data.get("phone", ""),
            role=validated_data["role"],
            created_by=organizer,
        )


class StaffSerializer(serializers.ModelSerializer):
    assigned_event_ids = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "phone",
            "role",
            "is_active",
            "date_joined",
            "assigned_event_ids",
        ]
        read_only_fields = ["id", "email", "role", "date_joined", "assigned_event_ids"]

    def get_assigned_event_ids(self, obj) -> list[int]:
        return list(obj.event_assignments.values_list("event_id", flat=True))


class StaffAssignEventsSerializer(serializers.Serializer):
    event_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
    )
