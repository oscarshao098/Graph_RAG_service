from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import render

from .repository import (
    search_by_keyword,
    search_by_label,
    search_by_content,
)


def _get_limit(request, default=50, max_limit=200):
    raw = request.query_params.get("limit", default)
    try:
        limit = int(raw)
    except (TypeError, ValueError):
        limit = default
    return min(max(limit, 1), max_limit)


class KeywordSearchAPIView(APIView):
    def get(self, request):
        keyword = request.query_params.get("keyword")
        limit = _get_limit(request)

        if not keyword:
            return Response(
                {"error": "keyword is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        results = search_by_keyword(keyword, limit=limit)

        return Response({
            "type": "keyword",
            "query": keyword,
            "count": len(results),
            "results": results,
        })


class LabelSearchAPIView(APIView):
    def get(self, request):
        label = request.query_params.get("label")
        limit = _get_limit(request)

        if not label:
            return Response(
                {"error": "label is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = search_by_label(label, limit=limit)

        return Response({
            "type": "label",
            "query": label,
            "keywords": data["keywords"],
            "count": len(data["results"]),
            "results": data["results"],
        })


class ContentSearchAPIView(APIView):
    def get(self, request):
        q = request.query_params.get("q")
        limit = _get_limit(request)

        if not q:
            return Response(
                {"error": "q is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        results = search_by_content(q, limit=limit)

        return Response({
            "type": "content",
            "query": q,
            "count": len(results),
            "results": results,
        })
    
def search_page(request):
    return render(request, "search/search.html")