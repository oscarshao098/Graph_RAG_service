
from django.urls import path

from .views import (
    KeywordSearchAPIView,
    LabelSearchAPIView,
    ContentSearchAPIView,
    search_page
)

urlpatterns = [
    path("keyword/", KeywordSearchAPIView.as_view(), name="search-keyword"),
    path("label/", LabelSearchAPIView.as_view(), name="search-label"),
    path("content/", ContentSearchAPIView.as_view(), name="search-content"),
    path("ui", search_page, name="search-ui"),
]