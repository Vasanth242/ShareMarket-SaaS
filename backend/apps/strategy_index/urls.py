from django.urls import path

from .views import IndexReplayView, IndexSnapshotView

urlpatterns = [
    path(
        "strategy-index/instances/<uuid:pk>/replay/",
        IndexReplayView.as_view(),
        name="index-replay",
    ),
    path(
        "strategy-index/instances/<uuid:pk>/snapshot/",
        IndexSnapshotView.as_view(),
        name="index-snapshot",
    ),
]
