from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from celery.result import AsyncResult
from bson.errors import InvalidId
from django.shortcuts import render
from service.celery import app
from .tasks import import_pdf_task, analyze_file_segments_task
from .repository import (list_segments_by_file, list_files, aggregate_keywords_from_segments,
                        upsert_keyword_labels, get_keyword_labels, list_keywords_by_label, list_keywords_with_labels, list_all_labels)

class PDFImportAPIView(APIView):
    def post(self, request):
        file_path = request.data.get("file_path")

        if not file_path:
            return Response(
                {"error": "file_path is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        task = import_pdf_task.delay(file_path)

        return Response(
            {
                "task_id": task.id,
                "status_url": f"/curation/import/status/?task_id={task.id}"
            },
            status=status.HTTP_202_ACCEPTED
        )


class PDFImportStatusAPIView(APIView):
    def get(self, request):
        task_id = request.query_params.get("task_id")

        if not task_id:
            return Response(
                {"error": "task_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        result = AsyncResult(task_id, app=app)
        state = result.state

        if state in ("PENDING", "STARTED", "RETRY", "PROGRESS"):
            return Response({
                "task_id": task_id,
                "state": state,
                "info": result.info if isinstance(result.info, dict) else None,
            })

        if state == "FAILURE":
            return Response({
                "task_id": task_id,
                "state": "FAILURE",
                "error": str(result.result),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response({
            "task_id": task_id,
            "state": "SUCCESS",
            "info": result.result,
        })


class FileSegmentsAPIView(APIView):
    def get(self, request, file_id):
        try:
            segments = list_segments_by_file(file_id)
        except InvalidId:
            return Response(
                {"error": "invalid file_id"},
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response({
            "file_id": file_id,
            "count": len(segments),
            "segments": segments,
        })
    
class FileAnalyzeAPIView(APIView):
    def post(self, request):
        file_id = request.data.get("file_id")

        if not file_id:
            return Response(
                {"error": "file_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        task = analyze_file_segments_task.delay(file_id)

        return Response(
            {
                "task_id": task.id,
                "status_url": f"/curation/analyze/status/?task_id={task.id}"
            },
            status=status.HTTP_202_ACCEPTED
        )

class FileAnalyzeStatusAPIView(APIView):
    def get(self, request):
        task_id = request.query_params.get("task_id")

        if not task_id:
            return Response(
                {"error": "task_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        result = AsyncResult(task_id, app=app)
        state = result.state

        if state in ("PENDING", "STARTED", "RETRY", "PROGRESS"):
            return Response({
                "task_id": task_id,
                "state": state,
                "info": result.info if isinstance(result.info, dict) else None,
            })

        if state == "FAILURE":
            return Response({
                "task_id": task_id,
                "state": "FAILURE",
                "error": str(result.result),
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response({
            "task_id": task_id,
            "state": "SUCCESS",
            "info": result.result,
        })

def import_page(request):
    return render(request, "curation/import_page.html")

def file_list_page(request):
    files = list_files(limit=50)
    return render(request, "curation/file_list.html", {"files": files})

def file_detail_page(request, file_id):
    segments = list_segments_by_file(file_id)
    return render(request, "curation/file_detail.html", {
        "file_id": file_id,
        "segments": segments,
    })

class KeywordListAPIView(APIView):
    def get(self, request):
        file_id = request.query_params.get("file_id")
        data = aggregate_keywords_from_segments(file_id=file_id)
        return Response({"count": len(data), "keywords": data})
    
class KeywordLabelsAPIView(APIView):
    def post(self, request, keyword):
        labels = request.data.get("labels", [])

        if not isinstance(labels, list):
            return Response(
                {"error": "labels must be a list"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if len(labels) > 3:
            return Response(
                {"error": "labels cannot exceed 3"},
                status=status.HTTP_400_BAD_REQUEST
            )

        upsert_keyword_labels(keyword, labels)
        data = get_keyword_labels(keyword)

        return Response({
            "keyword": keyword,
            "data": data,
        })
    
class LabelKeywordsAPIView(APIView):
    def get(self, request, label):
        data = list_keywords_by_label(label)
        return Response({
            "label": label,
            "count": len(data),
            "keywords": data,
        })

    
class KeywordsWithLabelsAPIView(APIView):
    def get(self, request):
        file_id = request.query_params.get("file_id")
        data = list_keywords_with_labels(file_id=file_id)

        return Response({
            "count": len(data),
            "results": data,
        })

def keyword_curation_page(request):
    return render(request, "curation/keyword_curation.html")

class LabelListAPIView(APIView):
    def get(self, request):
        data = list_all_labels()
        return Response({
            "count": len(data),
            "labels": data,
        })

def label_curation_page(request):
    return render(request, "curation/label_curation.html")