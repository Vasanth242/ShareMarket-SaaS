"""Administrative RBAC endpoints (server-side permission enforced)."""
from __future__ import annotations

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Permission, Role, RolePermission
from .permissions import HasRequiredPermissions
from .serializers import (
    PermissionSerializer,
    RoleSerializer,
    RoleUpdateSerializer,
)
from .services import invalidate_role_permissions


class AdminRoleListView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["admin.roles.manage"]

    def get(self, request, *args, **kwargs):
        roles = Role.objects.all()
        return Response(RoleSerializer(roles, many=True).data)


class AdminPermissionListView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["admin.roles.manage"]

    def get(self, request, *args, **kwargs):
        permissions = Permission.objects.all()
        return Response(PermissionSerializer(permissions, many=True).data)


class AdminRoleDetailView(APIView):
    permission_classes = [IsAuthenticated, HasRequiredPermissions]
    required_permissions = ["admin.roles.manage"]

    def get(self, request, pk, *args, **kwargs):
        role = get_object_or_404(Role, pk=pk)
        return Response(RoleSerializer(role).data)

    def patch(self, request, pk, *args, **kwargs):
        role = get_object_or_404(Role, pk=pk)
        if role.slug == "super_admin" and not request.user.is_superuser:
            raise PermissionDenied("Only superusers may modify the super_admin role.")

        serializer = RoleUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        with transaction.atomic():
            if "name" in data:
                role.name = data["name"]
            if "description" in data:
                role.description = data["description"]
            role.save()

            if "permissions" in data:
                perms = Permission.objects.filter(codename__in=data["permissions"])
                RolePermission.objects.filter(role=role).delete()
                RolePermission.objects.bulk_create(
                    [RolePermission(role=role, permission=p) for p in perms],
                    ignore_conflicts=True,
                )

        invalidate_role_permissions(role)
        return Response(RoleSerializer(role).data)
