from django.urls import path

from .views import StSnapshotView, StStepView

urlpatterns = [
    path(
        "strategy-st/instances/<uuid:pk>/step/",
        StStepView.as_view(),
        name="st-step",
    ),
    path(
        "strategy-st/instances/<uuid:pk>/snapshot/",
        StSnapshotView.as_view(),
        name="st-snapshot",
    ),
]
