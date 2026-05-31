from django.urls import path
from .views import (PDFImportAPIView, PDFImportStatusAPIView, FileSegmentsAPIView, 
                    FileAnalyzeAPIView, FileAnalyzeStatusAPIView, import_page, file_list_page, 
                    file_detail_page, KeywordListAPIView, KeywordLabelsAPIView, LabelKeywordsAPIView, 
                    KeywordsWithLabelsAPIView, keyword_curation_page, LabelListAPIView, label_curation_page)
urlpatterns = [
    path("import/pdf/", PDFImportAPIView.as_view(), name="import-pdf"),
    path("import/status/", PDFImportStatusAPIView.as_view(), name="import-status"),
    path("files/<str:file_id>/segments/", FileSegmentsAPIView.as_view(), name="file-segments"),
    path("analyze/file/", FileAnalyzeAPIView.as_view(), name="analyze-file"),
    path("analyze/status/", FileAnalyzeStatusAPIView.as_view(), name="analyze-status"),
    path("ui/import/", import_page, name="ui-import"),
    path("ui/files/", file_list_page, name="ui-file-list"),
    path("ui/files/<str:file_id>/", file_detail_page, name="ui-file-detail"),
    path("keywords/", KeywordListAPIView.as_view(), name="keyword-list"),
    path("keywords/<str:keyword>/labels/", KeywordLabelsAPIView.as_view(), name="keyword-labels"),
    path("labels/<str:label>/keywords/", LabelKeywordsAPIView.as_view(), name="label-keywords"),
    path("keywords/with-labels/", KeywordsWithLabelsAPIView.as_view(), name="keywords-with-labels"),
    path("ui/keywords/", keyword_curation_page, name="ui-keyword-curation"),
    path("labels/", LabelListAPIView.as_view(), name="label-list"),
    path("labels/<str:label>/keywords/", LabelKeywordsAPIView.as_view(), name="label-keywords"),
    path("ui/labels/", label_curation_page, name="ui-label-curation"),
]