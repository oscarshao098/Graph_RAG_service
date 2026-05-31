from service.shared.mongo import get_db

def upsert_one(collection: str, filter_query: dict, data: dict, set_on_insert: dict | None = None) -> dict:
    db = get_db()
    update_doc = {"$set": data}
    if set_on_insert:
        update_doc["$setOnInsert"] = set_on_insert

    result = db[collection].update_one(filter_query, update_doc, upsert=True)
    return {
        "matched": result.matched_count,
        "modified": result.modified_count,
        "upserted_id": str(result.upserted_id) if result.upserted_id else None,
    }


def find_many(
    collection: str,
    filter_query: dict,
    *,
    projection: dict | None = None,
    sort: list | None = None,
    limit: int | None = None
) -> list[dict]:

    db = get_db()
    cursor = db[collection].find(filter_query, projection)

    if sort:
        cursor = cursor.sort(sort)

    if limit:
        cursor = cursor.limit(limit)

    return list(cursor)


def delete_many(collection: str, filter_query: dict) -> int:
    db = get_db()
    result = db[collection].delete_many(filter_query)
    return result.deleted_count
