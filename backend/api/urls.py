from rest_framework.routers import DefaultRouter

from django.urls import path

from . import views

router = DefaultRouter()
router.register("properties", views.PropertyViewSet, basename="property")
router.register("reviews", views.ReviewViewSet, basename="review")
router.register("scrape-runs", views.ScrapeRunViewSet, basename="scraperun")

urlpatterns = [
    path("stats/summary/", views.stats_summary, name="stats-summary"),
    path("stats/trends/", views.stats_trends, name="stats-trends"),
    path("stats/topics/", views.stats_topics, name="stats-topics"),
] + router.urls
