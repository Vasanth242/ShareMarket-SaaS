from django.urls import path

from .views import (
    AdminPlanDetailView,
    AdminPlanListCreateView,
    AdminSubscriptionActionView,
    AdminSubscriptionDetailView,
    AdminSubscriptionEntitlementsView,
    AdminSubscriptionListCreateView,
    MyEntitlementDetailView,
    MyEntitlementListView,
    MySubscriptionDetailView,
    MySubscriptionListView,
    PlanListView,
)

urlpatterns = [
    # User
    path("plans/", PlanListView.as_view(), name="plans"),
    path("subscriptions/", MySubscriptionListView.as_view(), name="my-subscriptions"),
    path(
        "subscriptions/<uuid:pk>/",
        MySubscriptionDetailView.as_view(),
        name="my-subscription-detail",
    ),
    path("entitlements/", MyEntitlementListView.as_view(), name="my-entitlements"),
    path(
        "entitlements/<slug:strategy_slug>/",
        MyEntitlementDetailView.as_view(),
        name="my-entitlement-detail",
    ),
    # Admin: plans
    path("admin/plans/", AdminPlanListCreateView.as_view(), name="admin-plans"),
    path(
        "admin/plans/<uuid:pk>/",
        AdminPlanDetailView.as_view(),
        name="admin-plan-detail",
    ),
    # Admin: subscriptions
    path(
        "admin/subscriptions/",
        AdminSubscriptionListCreateView.as_view(),
        name="admin-subscriptions",
    ),
    path(
        "admin/subscriptions/<uuid:pk>/entitlements/",
        AdminSubscriptionEntitlementsView.as_view(),
        name="admin-subscription-entitlements",
    ),
    path(
        "admin/subscriptions/<uuid:pk>/<str:action>/",
        AdminSubscriptionActionView.as_view(),
        name="admin-subscription-action",
    ),
    path(
        "admin/subscriptions/<uuid:pk>/",
        AdminSubscriptionDetailView.as_view(),
        name="admin-subscription-detail",
    ),
]
