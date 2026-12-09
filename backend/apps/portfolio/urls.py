from django.urls import path

from .views import PaperPortfolioView, ReconciliationView

urlpatterns = [
    path("portfolio/", PaperPortfolioView.as_view(), name="paper-portfolio"),
    path(
        "portfolio/reconciliation/",
        ReconciliationView.as_view(),
        name="paper-portfolio-reconciliation",
    ),
]
