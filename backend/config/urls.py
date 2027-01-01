"""URL configuration."""
from django.conf import settings
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", include("apps.core.health_urls")),
    path("api/v1/", include("apps.core.api_urls")),
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.permissions.urls")),
    path("api/v1/", include("apps.subscriptions.urls")),
    path("api/v1/", include("apps.catalog.urls")),
    path("api/v1/", include("apps.plugins.urls")),
    path("api/v1/", include("apps.brokers.urls")),
    path("api/v1/", include("apps.marketdata.urls")),
    path("api/v1/", include("apps.instances.urls")),
    path("api/v1/", include("apps.risk.urls")),
    path("api/v1/", include("apps.execution.urls")),
    path("api/v1/", include("apps.audit.urls")),
    path("api/v1/", include("apps.notifications.urls")),
    path("api/v1/", include("apps.strategy_st.urls")),
    path("api/v1/", include("apps.strategy_index_st.urls")),
    path("api/v1/", include("apps.portfolio.urls")),
    path("api/v1/", include("apps.integration.urls")),
]

if getattr(settings, "LEGACY_INDEX_AVG_ENABLED", False):
    # Historical test/rollback surface only. Production/staging does not expose
    # the retired Index-avg APIs.
    urlpatterns += [
        path("api/v1/", include("apps.strategy_index.urls")),
        path("api/v1/", include("apps.index_paper.urls")),
    ]

handler404 = "apps.core.exceptions.not_found"
handler500 = "apps.core.exceptions.server_error"
