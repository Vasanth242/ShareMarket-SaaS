from django.urls import path

from .views import IndexSTEventListView, IndexSTStatusView

urlpatterns = [
    path("index-st/status/", IndexSTStatusView.as_view(), name="index-st-status"),
    path("index-st/events/", IndexSTEventListView.as_view(), name="index-st-events"),
]
