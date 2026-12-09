"""Account serializers. Never expose password or internal auth fields."""
from __future__ import annotations

from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.permissions.models import Role
from apps.permissions.services import (
    assign_role,
    user_permission_codenames,
    user_role_slugs,
)

from .models import UserProfile

User = get_user_model()


class UserMeSerializer(serializers.ModelSerializer):
    display_name = serializers.SerializerMethodField()
    timezone = serializers.SerializerMethodField()
    roles = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "username",
            "is_active",
            "is_superuser",
            "display_name",
            "timezone",
            "roles",
            "permissions",
            "date_joined",
        ]
        read_only_fields = fields

    def _profile(self, obj) -> UserProfile | None:
        return getattr(obj, "profile", None)

    def get_display_name(self, obj) -> str:
        profile = self._profile(obj)
        return profile.display_name if profile else ""

    def get_timezone(self, obj) -> str:
        profile = self._profile(obj)
        return profile.timezone if profile else ""

    def get_roles(self, obj) -> list[str]:
        return user_role_slugs(obj)

    def get_permissions(self, obj) -> list[str]:
        return sorted(user_permission_codenames(obj))


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    full_name = serializers.CharField(required=False, allow_blank=True, max_length=150)

    def validate_email(self, value: str) -> str:
        email = value.strip().lower()
        # Generic error to avoid account enumeration.
        if User.objects.filter(username__iexact=email).exists() or User.objects.filter(
            email__iexact=email
        ).exists():
            raise serializers.ValidationError("Registration could not be completed.")
        return email

    def validate_password(self, value: str) -> str:
        try:
            password_validation.validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value

    def create(self, validated_data):
        email = validated_data["email"]
        user = User.objects.create_user(
            username=email, email=email, password=validated_data["password"]
        )
        profile = user.profile
        profile.display_name = validated_data.get("full_name", "")
        profile.save(update_fields=["display_name", "updated_at"])
        try:
            assign_role(user, "user")
        except Role.DoesNotExist:
            pass
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class ProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = UserProfile
        fields = ["email", "display_name", "timezone", "updated_at"]
        read_only_fields = ["email", "updated_at"]


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_current_password(self, value: str) -> str:
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate_new_password(self, value: str) -> str:
        try:
            password_validation.validate_password(value, self.context["request"].user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value


class AdminUserSerializer(serializers.ModelSerializer):
    display_name = serializers.SerializerMethodField()
    roles = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "username",
            "is_active",
            "is_superuser",
            "display_name",
            "roles",
            "date_joined",
        ]
        read_only_fields = fields

    def get_display_name(self, obj) -> str:
        profile = getattr(obj, "profile", None)
        return profile.display_name if profile else ""

    def get_roles(self, obj) -> list[str]:
        return user_role_slugs(obj)


class AdminUserUpdateSerializer(serializers.Serializer):
    is_active = serializers.BooleanField(required=False)
    roles = serializers.ListField(child=serializers.CharField(), required=False)
