from django.urls import path

from .views import (
    BrokerAdapterDetailView,
    BrokerAdapterListView,
    BrokerConnectionDetailView,
    BrokerConnectionDisableView,
    BrokerConnectionDisconnectView,
    BrokerConnectionEnableView,
    BrokerConnectionListView,
    BrokerConnectionValidateView,
)

urlpatterns = [
    path("brokers/", BrokerAdapterListView.as_view(), name="brokers"),
    path("brokers/<str:broker_id>/", BrokerAdapterDetailView.as_view(), name="broker-detail"),
    path(
        "broker-connections/",
        BrokerConnectionListView.as_view(),
        name="broker-connections",
    ),
    path(
        "broker-connections/<uuid:pk>/validate/",
        BrokerConnectionValidateView.as_view(),
        name="broker-connection-validate",
    ),
    path(
        "broker-connections/<uuid:pk>/disconnect/",
        BrokerConnectionDisconnectView.as_view(),
        name="broker-connection-disconnect",
    ),
    path(
        "broker-connections/<uuid:pk>/disable/",
        BrokerConnectionDisableView.as_view(),
        name="broker-connection-disable",
    ),
    path(
        "broker-connections/<uuid:pk>/enable/",
        BrokerConnectionEnableView.as_view(),
        name="broker-connection-enable",
    ),
    path(
        "broker-connections/<uuid:pk>/",
        BrokerConnectionDetailView.as_view(),
        name="broker-connection-detail",
    ),
]
