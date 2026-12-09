from django.urls import path

from .views import (
    PluginDetailView,
    PluginHealthView,
    PluginListView,
    PluginSchemaView,
    PluginValidateConfigView,
)

urlpatterns = [
    path("plugins/", PluginListView.as_view(), name="plugins"),
    path("plugins/<str:plugin_id>/", PluginDetailView.as_view(), name="plugin-detail"),
    path(
        "plugins/<str:plugin_id>/schema/",
        PluginSchemaView.as_view(),
        name="plugin-schema",
    ),
    path(
        "plugins/<str:plugin_id>/validate-config/",
        PluginValidateConfigView.as_view(),
        name="plugin-validate-config",
    ),
    path(
        "plugins/<str:plugin_id>/health/",
        PluginHealthView.as_view(),
        name="plugin-health",
    ),
]
