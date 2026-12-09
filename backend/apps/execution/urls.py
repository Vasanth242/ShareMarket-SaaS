from django.urls import path

from .views import (
    OrderIntentDetailView,
    OrderIntentExecuteView,
    OrderIntentListCreateView,
    PaperOrderDetailView,
    PaperOrderListView,
)

urlpatterns = [
    path("order-intents/", OrderIntentListCreateView.as_view(), name="order-intents"),
    path(
        "order-intents/<uuid:pk>/execute/",
        OrderIntentExecuteView.as_view(),
        name="order-intent-execute",
    ),
    path(
        "order-intents/<uuid:pk>/",
        OrderIntentDetailView.as_view(),
        name="order-intent-detail",
    ),
    path("paper-orders/", PaperOrderListView.as_view(), name="paper-orders"),
    path(
        "paper-orders/<uuid:pk>/",
        PaperOrderDetailView.as_view(),
        name="paper-order-detail",
    ),
]
