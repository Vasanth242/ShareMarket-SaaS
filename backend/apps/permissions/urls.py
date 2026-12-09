from django.urls import path

from .views import (
    AdminPermissionListView,
    AdminRoleDetailView,
    AdminRoleListView,
)

urlpatterns = [
    path("admin/roles/", AdminRoleListView.as_view(), name="admin-roles"),
    path("admin/roles/<int:pk>/", AdminRoleDetailView.as_view(), name="admin-role-detail"),
    path(
        "admin/permissions/",
        AdminPermissionListView.as_view(),
        name="admin-permissions",
    ),
]
