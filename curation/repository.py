from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import hashlib

from bson import ObjectId

from service.shared.mongo_service import upsert_one, find_many


FILES_COL = "files"
SEGMENTS_COL = "segments"
KEYWORD_LABELS_COL = "keyword_labels"

def _utcnow():
    return datetime.now(timezone.utc)


def sha256_of_file(file_path: str, chunk_size: int = 1024 * 1024) -> str:
    """Compute sha256 for de-duplication."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def ensure_object_id(value) -> ObjectId:
    """Accept ObjectId or its str form."""
    if isinstance(value, ObjectId):
        return value
    return ObjectId(str(value))


def upsert_file_pdf(file_path: str) -> ObjectId:
    """
    Register a PDF file in `files` by sha256 (dedupe key).
    Returns Mongo ObjectId of the file document (existing or newly inserted).
    """
    p = Path(file_path)
    if not p.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    if not p.is_file():
        raise ValueError(f"Not a file: {file_path}")

    file_hash = sha256_of_file(str(p))
    now = _utcnow()

    # Upsert by stable dedupe key
    result = upsert_one(
        collection=FILES_COL,
        filter_query={"sha256": file_hash},
        data={
            "source": {"type": "local_path", "path": str(p)},
            "filename": p.name,
            "file_type": "pdf",
            "sha256": file_hash,
            "size_bytes": p.stat().st_size,
            "status": "REGISTERED",
            "updated_at": now,
            # created_at only set on insert (handled below)
        },
        set_on_insert={
            "created_at": now,
        },
    )

    # If newly inserted, upsert_one returns upserted_id (string).
    if result["upserted_id"]:
        return ObjectId(result["upserted_id"])

    # Existing doc: fetch its _id via sha256 (cheap lookup)
    docs = find_many(
        collection=FILES_COL,
        filter_query={"sha256": file_hash},
        projection={"_id": 1},
        limit=1,
    )
    if not docs:
        raise RuntimeError("Upsert succeeded but cannot re-fetch file _id (unexpected).")
    return docs[0]["_id"]


def update_file_pages(file_id: ObjectId | str, num_pages: int) -> None:
    """Update file-level metadata after extraction."""
    fid = ensure_object_id(file_id)
    upsert_one(
        collection=FILES_COL,
        filter_query={"_id": fid},
        data={
            "num_pages": num_pages,
            "status": "EXTRACTED",
            "updated_at": _utcnow(),
        },
    )


def upsert_segment_pdf_page(
    file_id: ObjectId | str,
    page_no: int,
    text: str,
    *,
    engine: str = "pypdf",
    ok: bool = True,
    error: str | None = None,
) -> None:
    """
    Upsert one page segment into `segments` with unique key (file_id, segment_type, page_no).
    """
    fid = ensure_object_id(file_id)
    now = _utcnow()

    normalized_text = (text or "").strip()
    status = "EMPTY" if not normalized_text else "EXTRACTED"

    upsert_one(
        collection=SEGMENTS_COL,
        filter_query={
            "file_id": fid,
            "segment_type": "pdf_page",
            "page_no": page_no,
        },  
        data={
            "file_id": fid,
            "segment_type": "pdf_page",
            "page_no": page_no,
            "text": normalized_text,
            "char_count": len(normalized_text),
            "extract": {"engine": engine, "ok": ok, "error": error},
            "status": status,
            "analysis": {
                "status": "PENDING",
                "model": None,
                "summary": None,
                "keywords": [],
                "updated_at": None,
            },
            "updated_at": now,
        },
        set_on_insert={"created_at": now},
    )

def _serialize_doc(doc: dict) -> dict:
    result = {}
    for k, v in doc.items():
        if isinstance(v, ObjectId):
            result[k] = str(v)
        elif isinstance(v, datetime):
            result[k] = v.isoformat()
        elif isinstance(v, dict):
            result[k] = _serialize_doc(v)
        elif isinstance(v, list):
            result[k] = [
                _serialize_doc(item) if isinstance(item, dict) else item
                for item in v
            ]
        else:
            result[k] = v
    return result

def list_segments_by_file(file_id: ObjectId | str, *, with_text: bool = True) -> list[dict]:
    """Get all segments of a file, sorted by page_no."""
    fid = ensure_object_id(file_id)
    projection = None if with_text else {"text": 0}
    docs = find_many(
        collection=SEGMENTS_COL,
        filter_query={"file_id": fid, "segment_type": "pdf_page"},
        projection=projection,
        sort=[("page_no", 1)],
    )
    return [_serialize_doc(doc) for doc in docs]

def list_segments_for_analysis(file_id: str | None = None) -> list[dict]:
    filter_query = {
        "segment_type": "pdf_page",
        "status": {"$in": ["EXTRACTED", "EMPTY"]},
        "analysis.status": {"$in": ["PENDING", "DONE"]},
    }
    if file_id:
        filter_query["file_id"] = ensure_object_id(file_id)

    return find_many(
        collection=SEGMENTS_COL,
        filter_query=filter_query,
        sort=[("page_no", 1)],
    )

def update_segment_analysis(
    segment_id: str,
    *,
    model: str,
    summary: str,
    keywords: list[str],
    status: str = "DONE",
) -> None:
    sid = ensure_object_id(segment_id)
    now = _utcnow()

    upsert_one(
        collection=SEGMENTS_COL,
        filter_query={"_id": sid},
        data={
            "analysis": {
                "status": status,
                "model": model,
                "summary": summary,
                "keywords": keywords,
                "updated_at": now,
            },
            "updated_at": now,
        },
    )
def list_files(limit: int | None = None) -> list[dict]:
    docs = find_many(
        collection=FILES_COL,
        filter_query={},
        sort=[("created_at", -1)],
        limit=limit,
    )
    return [_serialize_doc(doc) for doc in docs]

def upsert_keyword_labels(keyword: str, labels: list[str]) -> None:
    now = _utcnow()

    cleaned_keyword = (keyword or "").strip()
    cleaned_labels = []
    seen = set()

    for label in labels or []:
        if not isinstance(label, str):
            continue
        value = label.strip()
        if not value:
            continue
        if value not in seen:
            cleaned_labels.append(value)
            seen.add(value)

    cleaned_labels = cleaned_labels[:3]

    upsert_one(
        collection=KEYWORD_LABELS_COL,
        filter_query={"keyword": cleaned_keyword},
        data={
            "keyword": cleaned_keyword,
            "labels": cleaned_labels,
            "updated_at": now,
        },
        set_on_insert={"created_at": now},
    )
def get_keyword_labels(keyword: str) -> dict | None:
    docs = find_many(
        collection=KEYWORD_LABELS_COL,
        filter_query={"keyword": keyword.strip()},
        limit=1,
    )
    if not docs:
        return None
    return _serialize_doc(docs[0])

def list_keywords_by_label(label: str) -> list[dict]:
    docs = find_many(
        collection=KEYWORD_LABELS_COL,
        filter_query={"labels": label.strip()},
        sort=[("updated_at", -1)],
    )
    return [_serialize_doc(doc) for doc in docs]

def list_all_keyword_labels(limit: int | None = None) -> list[dict]:
    docs = find_many(
        collection=KEYWORD_LABELS_COL,
        filter_query={},
        sort=[("updated_at", -1)],
        limit=limit,
    )
    return [_serialize_doc(doc) for doc in docs]

def aggregate_keywords_from_segments(file_id: str | None = None) -> list[dict]:
    filter_query = {
        "analysis.keywords": {"$exists": True, "$ne": []}
    }

    if file_id:
        filter_query["file_id"] = ensure_object_id(file_id)

    docs = find_many(
        collection=SEGMENTS_COL,
        filter_query=filter_query,
        projection={"analysis.keywords": 1, "file_id": 1},
    )

    counter = {}

    for doc in docs:
        keywords = doc.get("analysis", {}).get("keywords", [])
        for kw in keywords:
            if not isinstance(kw, str):
                continue
            key = kw.strip()
            if not key:
                continue

            if key not in counter:
                counter[key] = 0
            counter[key] += 1

    results = [
        {"keyword": k, "count": v}
        for k, v in counter.items()
    ]
    results.sort(key=lambda x: (-x["count"], x["keyword"]))
    return results

def list_keywords_with_labels(file_id: str | None = None) -> list[dict]:
    """
    Merge:
    1. aggregated keywords from segments
    2. manually curated labels from keyword_labels collection
    """
    keyword_stats = aggregate_keywords_from_segments(file_id=file_id)

    label_docs = find_many(
        collection=KEYWORD_LABELS_COL,
        filter_query={},
        projection={"_id": 0, "keyword": 1, "labels": 1},
    )

    label_map = {}
    for doc in label_docs:
        keyword = (doc.get("keyword") or "").strip()
        if not keyword:
            continue
        label_map[keyword] = doc.get("labels", [])

    merged = []
    for item in keyword_stats:
        keyword = item["keyword"]
        merged.append({
            "keyword": keyword,
            "count": item["count"],
            "labels": label_map.get(keyword, []),
        })

    return merged

def list_all_labels() -> list[dict]:
    docs = find_many(
        collection=KEYWORD_LABELS_COL,
        filter_query={},
        projection={"_id": 0, "labels": 1},
    )

    counter = {}

    for doc in docs:
        for label in doc.get("labels", []):
            label = (label or "").strip()
            if not label:
                continue
            counter[label] = counter.get(label, 0) + 1

    results = [
        {"label": label, "count": count}
        for label, count in counter.items()
    ]

    results.sort(key=lambda x: (-x["count"], x["label"]))
    return results