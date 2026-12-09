"""Subscription & entitlement API (user + admin)."""
from __future__ import annotations

from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import audit
from apps.permissions.ownership import get_owned_object_or_404
from apps.permissions.permissions import HasRequiredPermissions

from . import entitlements, services
from .models import Subscription, SubscriptionPlan
from .serializers import (
    EntitlementSerializer,
    PlanAdminSerializer,
    PlanSerializer,
    SubscriptionActivateSerializer,
    SubscriptionCreateSerializer,
    SubscriptionRenewSerializer,
    SubscriptionSerializer,
)

User = get_user_model()


# --- User endpoints ---------------------------------------------------------
class PlanListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        plans = SubscriptionPlan.objects.filter(is_enabled=True).prefetch_related(
            "strategies"
        )
        return Response(PlanSerializer(plans, many=True).data)


class MySubscriptionListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        subs = (
            Subscription.objects.filter(user=request.user)
            .select_related("user", "plan")
            .prefetch_related("plan__strategies", "entitlements__strategy")
        )
        return Response(SubscriptionSerializer(subs, many=True).data)


class MySubscriptionDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        sub = get_owned_object_or_404(
            Subscription, request.user, owner_field="user", pk=pk
        )
        return Response(SubscriptionSerializer(sub).data)


class MyEntitlementListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        ents = entitlements.list_entitlements(request.user)
        return Response(EntitlementSerializer(ents, many=True).data)


class MyEntitlementDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, strategy_slug, *args, **kwargs):
        ent = entitlements.get_entitlement(request.user, strategy_slug)
        if ent is None:
            raise NotFound("No entitlement for this strategy.")
        return Response(EntitlementSerializer(ent).data)


# --- Admin: plans -----------------------------------------------------------
class AdminPlanListCreateView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["admin.plans.manage"]

    def get(self, request, *args, **kwargs):
        plans = SubscriptionPlan.objects.prefetch_related("strategies").all()
        return Response(PlanSerializer(plans, many=True).data)

    def post(self, request, *args, **kwargs):
        serializer = PlanAdminSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        plan = serializer.save()
        audit("plan.created", actor=request.user, target=str(plan.id))
        return Response(
            PlanSerializer(plan).data, status=status.HTTP_201_CREATED
        )


class AdminPlanDetailView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["admin.plans.manage"]

    def get(self, request, pk, *args, **kwargs):
        plan = get_object_or_404(SubscriptionPlan, pk=pk)
        return Response(PlanSerializer(plan).data)

    def patch(self, request, pk, *args, **kwargs):
        plan = get_object_or_404(SubscriptionPlan, pk=pk)
        serializer = PlanAdminSerializer(plan, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        plan = serializer.save()
        audit("plan.updated", actor=request.user, target=str(plan.id))
        return Response(PlanSerializer(plan).data)


# --- Admin: subscriptions ---------------------------------------------------
class AdminSubscriptionListCreateView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["admin.subscriptions.manage"]

    def get(self, request, *args, **kwargs):
        qs = (
            Subscription.objects.select_related("user", "plan")
            .prefetch_related("plan__strategies", "entitlements__strategy")
            .order_by("-created_at")
        )
        user_id = request.query_params.get("user_id")
        if user_id:
            qs = qs.filter(user_id=user_id)
        status_param = request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        return Response(SubscriptionSerializer(qs, many=True).data)

    def post(self, request, *args, **kwargs):
        serializer = SubscriptionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user = User.objects.filter(pk=data["user_id"]).first()
        if user is None:
            raise ValidationError({"user_id": "User not found."})
        plan = SubscriptionPlan.objects.filter(pk=data["plan_id"]).first()
        if plan is None:
            raise ValidationError({"plan_id": "Plan not found."})

        try:
            sub = services.create_subscription(
                user=user,
                plan=plan,
                start_at=data.get("start_at"),
                expires_at=data.get("expires_at"),
                status=data.get("status", Subscription.Status.ACTIVE),
            )
        except services.SubscriptionError as exc:
            raise ValidationError(str(exc))

        audit(
            "subscription.created",
            actor=request.user,
            target=str(sub.id),
            user_id=user.pk,
        )
        return Response(
            SubscriptionSerializer(sub).data, status=status.HTTP_201_CREATED
        )


class AdminSubscriptionDetailView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["admin.subscriptions.manage"]

    def get(self, request, pk, *args, **kwargs):
        sub = get_object_or_404(Subscription, pk=pk)
        return Response(SubscriptionSerializer(sub).data)


class AdminSubscriptionEntitlementsView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["admin.subscriptions.manage"]

    def get(self, request, pk, *args, **kwargs):
        sub = get_object_or_404(Subscription, pk=pk)
        ents = sub.entitlements.select_related("strategy").order_by("strategy__name")
        return Response(EntitlementSerializer(ents, many=True).data)


class AdminSubscriptionActionView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["admin.subscriptions.manage"]

    def post(self, request, pk, action, *args, **kwargs):
        sub = get_object_or_404(Subscription, pk=pk)
        try:
            if action == "activate":
                serializer = SubscriptionActivateSerializer(data=request.data)
                serializer.is_valid(raise_exception=True)
                sub = services.activate(sub, serializer.validated_data.get("expires_at"))
            elif action == "suspend":
                sub = services.suspend(sub)
            elif action == "cancel":
                sub = services.cancel(sub)
            elif action == "expire":
                sub = services.expire(sub)
            elif action == "renew":
                serializer = SubscriptionRenewSerializer(data=request.data)
                serializer.is_valid(raise_exception=True)
                sub = services.renew(sub, **serializer.validated_data)
            else:
                raise ValidationError("Unknown action.")
        except services.SubscriptionError as exc:
            raise ValidationError(str(exc))

        audit(f"subscription.{action}", actor=request.user, target=str(sub.id))
        return Response(SubscriptionSerializer(sub).data)
