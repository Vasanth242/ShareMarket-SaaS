"""Authentication, profile and admin user endpoints (Phase 3)."""
from __future__ import annotations

import logging

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.permissions.ownership import get_owned_object_or_404
from apps.permissions.permissions import HasRequiredPermissions
from apps.permissions.services import (
    set_user_roles,
    user_has_permission,
    user_role_slugs,
)
from apps.audit.services import record as audit_record

from .cookies import clear_refresh_cookie, set_refresh_cookie
from .models import UserProfile
from .tokens import revoke_refresh_tokens
from .serializers import (
    AdminUserSerializer,
    AdminUserUpdateSerializer,
    LoginSerializer,
    PasswordChangeSerializer,
    ProfileSerializer,
    RegisterSerializer,
    UserMeSerializer,
)

logger = logging.getLogger("apps.accounts")
User = get_user_model()


class AuthError(APIException):
    """401 that is not downgraded to 403 by DRF on unauthenticated views."""

    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "Authentication failed."
    default_code = "authentication_failed"


def _issue_tokens(user):
    refresh = RefreshToken.for_user(user)
    return str(refresh.access_token), refresh


class RegisterView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    def post(self, request, *args, **kwargs):
        if not getattr(settings, "REGISTRATION_ENABLED", True):
            raise PermissionDenied("Registration is disabled.")
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserMeSerializer(user).data, status=status.HTTP_201_CREATED)


@method_decorator(ensure_csrf_cookie, name="post")
class LoginView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request, *args, **kwargs):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        password = serializer.validated_data["password"]

        user = authenticate(request, username=email, password=password)
        if user is None or not user.is_active:
            logger.warning("Authentication failed for %s", email)
            raise AuthError("Invalid credentials.")

        access, refresh = _issue_tokens(user)
        response = Response({"access": access, "user": UserMeSerializer(user).data})
        set_refresh_cookie(response, refresh)
        return response


@method_decorator(csrf_protect, name="post")
class RefreshView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    def post(self, request, *args, **kwargs):
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if not raw:
            raise AuthError("Missing refresh token.")

        try:
            token = RefreshToken(raw)
            # Reject rotated/revoked tokens (requires the blacklist app).
            token.check_blacklist()
        except TokenError as exc:
            raise AuthError("Invalid or expired refresh token.") from exc

        user = User.objects.filter(pk=token.get("user_id")).first()
        if user is None or not user.is_active:
            raise AuthError("Account is not active.")

        # Rotate: invalidate the presented token, issue a new pair.
        try:
            token.blacklist()
        except AttributeError:  # blacklist app disabled
            pass

        access, new_refresh = _issue_tokens(user)
        response = Response({"access": access, "user": UserMeSerializer(user).data})
        set_refresh_cookie(response, new_refresh)
        return response


@method_decorator(csrf_protect, name="post")
class LogoutView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    def post(self, request, *args, **kwargs):
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if raw:
            try:
                RefreshToken(raw).blacklist()
            except (TokenError, AttributeError):
                pass
        response = Response({"status": "logged_out"})
        clear_refresh_cookie(response)
        return response


@method_decorator(ensure_csrf_cookie, name="get")
class CsrfView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        return Response({"status": "csrf_cookie_set"})


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        return Response(UserMeSerializer(request.user).data)


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        return Response(ProfileSerializer(profile).data)

    def patch(self, request, *args, **kwargs):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        serializer = ProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ProfileDetailView(APIView):
    """Object-level authorization demo: a user may only fetch their own profile by id."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        profile = get_owned_object_or_404(
            UserProfile, request.user, owner_field="user", pk=pk
        )
        return Response(ProfileSerializer(profile).data)


class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        serializer = PasswordChangeSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        revoked = revoke_refresh_tokens(request.user)
        audit_record(
            event="auth.password_changed",
            actor=request.user,
            user=request.user,
            resource_type="User",
            resource_id=str(request.user.pk),
            metadata={"refresh_tokens_revoked": revoked},
        )
        response = Response({"status": "password_changed"})
        clear_refresh_cookie(response)
        return response


class AdminUserListView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["admin.users.manage"]

    def get(self, request, *args, **kwargs):
        users = User.objects.all().order_by("id")
        return Response(AdminUserSerializer(users, many=True).data)


class AdminUserDetailView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["admin.users.manage"]

    def get(self, request, pk, *args, **kwargs):
        user = get_object_or_404(User, pk=pk)
        return Response(AdminUserSerializer(user).data)

    def patch(self, request, pk, *args, **kwargs):
        target = get_object_or_404(User, pk=pk)
        serializer = AdminUserUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        actor = request.user

        # --- privilege-escalation guards -----------------------------------
        if "roles" in data:
            if not user_has_permission(actor, "admin.roles.manage"):
                raise PermissionDenied("Missing permission to change roles.")
            requested = set(data["roles"])
            current = set(user_role_slugs(target))
            if ("super_admin" in requested or "super_admin" in current) and not actor.is_superuser:
                raise PermissionDenied(
                    "Only superusers may assign or remove the super_admin role."
                )

        if "is_active" in data:
            if target.pk == actor.pk and data["is_active"] is False:
                raise PermissionDenied("You cannot deactivate your own account.")
            if target.is_superuser and not actor.is_superuser:
                raise PermissionDenied("Only superusers may modify a superuser account.")

        # --- apply ----------------------------------------------------------
        if "roles" in data:
            set_user_roles(target, list(data["roles"]))
        if "is_active" in data:
            target.is_active = data["is_active"]
            target.save(update_fields=["is_active"])

        return Response(AdminUserSerializer(target).data)
