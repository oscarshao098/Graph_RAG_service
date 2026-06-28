from __future__ import annotations

from bson import ObjectId
from datetime import datetime

from service.shared.mongo_service import find_many


SEGMENTS_COL = "segments"
FILES_COL = "files"
KEYWORD_LABELS_COL = "keyword_labels"


def _serialize_value(value):
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _serialize_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_serialize_value(v) for v in value]
    return value


def _serialize_doc(doc: dict) -> dict:
    return {k: _serialize_value(v) for k, v in doc.items()}


def _text_preview(text: str | None, limit: int = 300) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return text[:limit] + "..."


def _format_segment_result(seg: dict, file_map: dict | None = None) -> dict:
    analysis = seg.get("analysis") or {}
    file_id = str(seg.get("file_id"))
    file_info = (file_map or {}).get(file_id, {})

    return {
        "segment_id": str(seg.get("_id")),
        "file_id": file_id,
        "filename": file_info.get("filename"),
        "file_type": file_info.get("file_type"),
        "page_no": seg.get("page_no"),
        "segment_type": seg.get("segment_type"),
        "status": seg.get("status"),
        "summary": analysis.get("summary"),
        "keywords": analysis.get("keywords", []),
        "analysis_status": analysis.get("status"),
        "text_preview": _text_preview(seg.get("text")),
    }


def search_by_keyword(keyword: str, limit: int = 50) -> list[dict]:
    keyword = (keyword or "").strip()
    if not keyword:
        return []

    docs = find_many(
        collection=SEGMENTS_COL,
        filter_query={"analysis.keywords": keyword},
        projection={
            "_id": 1,
            "file_id": 1,
            "page_no": 1,
            "segment_type": 1,
            "status": 1,
            "text": 1,
            "analysis": 1,
        },
        sort=[("page_no", 1)],
        limit=limit,
    )

    return _format_segment_results(docs)


def get_keywords_by_label(label: str) -> list[str]:
    label = (label or "").strip()
    if not label:
        return []

    docs = find_many(
        collection=KEYWORD_LABELS_COL,
        filter_query={"labels": label},
        projection={"_id": 0, "keyword": 1},
    )

    keywords = []
    for doc in docs:
        kw = (doc.get("keyword") or "").strip()
        if kw:
            keywords.append(kw)

    return keywords


def search_by_label(label: str, limit: int = 50) -> dict:
    label = (label or "").strip()
    if not label:
        return {
            "label": label,
            "keywords": [],
            "results": [],
        }

    keywords = get_keywords_by_label(label)

    if not keywords:
        return {
            "label": label,
            "keywords": [],
            "results": [],
        }

    docs = find_many(
        collection=SEGMENTS_COL,
        filter_query={"analysis.keywords": {"$in": keywords}},
        projection={
            "_id": 1,
            "file_id": 1,
            "page_no": 1,
            "segment_type": 1,
            "status": 1,
            "text": 1,
            "analysis": 1,
        },
        sort=[("page_no", 1)],
        limit=limit,
    )

    return {
        "label": label,
        "keywords": keywords,
        "results": [_format_segment_result(doc) for doc in docs],
    }


def search_by_content(q: str, limit: int = 50) -> list[dict]:
    q = (q or "").strip()
    if not q:
        return []

    docs = find_many(
        collection=SEGMENTS_COL,
        filter_query={
            "$or": [
                {"text": {"$regex": q, "$options": "i"}},
                {"analysis.summary": {"$regex": q, "$options": "i"}},
            ]
        },
        projection={
            "_id": 1,
            "file_id": 1,
            "page_no": 1,
            "segment_type": 1,
            "status": 1,
            "text": 1,
            "analysis": 1,
        },
        sort=[("page_no", 1)],
        limit=limit,
    )

    return [_format_segment_result(doc) for doc in docs]

def _build_file_map(file_ids: list[str]) -> dict:
    object_ids = []

    for fid in file_ids:
        try:
            object_ids.append(ObjectId(fid))
        except Exception:
            continue

    docs = find_many(
        collection=FILES_COL,
        filter_query={"_id": {"$in": object_ids}},
        projection={"filename": 1, "file_type": 1},
    )

    return {
        str(doc["_id"]): {
            "filename": doc.get("filename"),
            "file_type": doc.get("file_type"),
        }
        for doc in docs
    }

def _format_segment_results(docs: list[dict]) -> list[dict]:
    file_ids = list({str(doc.get("file_id")) for doc in docs if doc.get("file_id")})
    file_map = _build_file_map(file_ids)
    return [_format_segment_result(doc, file_map=file_map) for doc in docs]