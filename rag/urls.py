from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import DocumentViewSet, HomeView, QueryLogViewSet, QueryViewSet

router = DefaultRouter()
router.register(r"documents", DocumentViewSet, basename="document")
router.register(r"query", QueryViewSet, basename="query")
router.register(r"query-logs", QueryLogViewSet, basename="query-log")

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("api/", include(router.urls)),
]
