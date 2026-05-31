from service.shared.mongo import get_db

db = get_db()

db.files.create_index("sha256", unique=True)

db.segments.create_index(
    [("file_id", 1), ("segment_type", 1), ("page_no", 1)],
    unique=True
)

db.segments.create_index([("file_id", 1), ("page_no", 1)])
db.segments.create_index("analysis.keywords")
db.segments.create_index("analysis.status")
db.segments.create_index("status")

db.keyword_labels.create_index("keyword", unique=True)
db.keyword_labels.create_index("labels")