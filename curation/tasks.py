from __future__ import annotations

from celery import shared_task
from pypdf import PdfReader
from curation.repository import (
    list_segments_for_analysis,
    update_segment_analysis,
)
from service.shared.ai_service import analyze_text_with_azure

from curation.repository import (
    upsert_file_pdf,
    upsert_segment_pdf_page,
    update_file_pages,
)

@shared_task(bind=True)
def import_pdf_task(self, file_path: str) -> dict:
    """
    Ingest a PDF from local path.
    - Register file in `files` (dedupe by sha256)
    - Extract each page text
    - Upsert into `segments` (one page = one segment)
    - Update `files.num_pages`
    """
    # Step 1: register file
    file_id = upsert_file_pdf(file_path)

    # Step 2: extract pages
    reader = PdfReader(file_path)
    num_pages = len(reader.pages)

    for idx, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
            upsert_segment_pdf_page(
                file_id=file_id,
                page_no=idx,
                text=text,
                engine="pypdf",
                ok=True,
                error=None,
            )
        except Exception as e:
            # keep a segment record even if extraction fails
            upsert_segment_pdf_page(
                file_id=file_id,
                page_no=idx,
                text="",
                engine="pypdf",
                ok=False,
                error=str(e),
            )
            # optionally: continue; do not fail entire job for one page

        # Optional: report progress (visible via AsyncResult.info if you set it)
        self.update_state(
            state="PROGRESS",
            meta={"current": idx, "total": num_pages, "file_id": str(file_id)},
        )

    # Step 3: update file metadata
    update_file_pages(file_id, num_pages)

    return {"file_id": str(file_id), "num_pages": num_pages}



@shared_task(bind=True)
def analyze_file_segments_task(self, file_id: str) -> dict:
    # segments = list_segments_for_analysis(file_id)    
    segments = list_segments_for_analysis(file_id)[:2]

    total = len(segments)
    done = 0

    for seg in segments:
        result = analyze_text_with_azure(seg.get("text", ""))

        update_segment_analysis(
            segment_id=str(seg["_id"]),
            model=result["model"],
            summary=result["summary"],
            keywords=result["keywords"],
            status="DONE",
        )

        done += 1
        self.update_state(
            state="PROGRESS",
            meta={"current": done, "total": total, "file_id": file_id},
        )

    return {
        "file_id": file_id,
        "analyzed_segments": done,
    }