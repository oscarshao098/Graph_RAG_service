from __future__ import annotations
from django.db import models
# app/models.py
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Optional, Any, Dict, List

from bson import ObjectId
from pymongo.collection import Collection

from service.shared.mongo import get_collection


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Comment:
    user_id: str
    user_test: str
    content: str
    created_at: datetime = None
    _id: Optional[ObjectId] = None

    def to_mongo(self) -> Dict[str, Any]:
        d = asdict(self)
        # dataclass 會把 _id 也放進去，MongoDB 欄位就是 _id
        if d["_id"] is None:
            d.pop("_id")
        if d["created_at"] is None:
            d["created_at"] = utcnow()
        return d

    @staticmethod
    def from_mongo(doc: Dict[str, Any]) -> "Comment":
        return Comment(
            _id=doc.get("_id"),
            user_id=doc["user_id"],
            content=doc["content"],
            created_at=doc.get("created_at"),
        )


class CommentRepo:
    """
    專門負責跟 MongoDB comments collection 溝通（CRUD）
    """
    COL_NAME = "comments"

    @classmethod
    def col(cls) -> Collection:
        return get_collection(cls.COL_NAME)

    @classmethod
    def ensure_indexes(cls) -> None:
        # 常用：用 created_at 排序、用 user_id 查詢
        cls.col().create_index("created_at")
        cls.col().create_index("user_id")

    @classmethod
    def create(cls, comment: Comment) -> Comment:
        res = cls.col().insert_one(comment.to_mongo())
        comment._id = res.inserted_id
        if comment.created_at is None:
            comment.created_at = utcnow()
        return comment

    @classmethod
    def list_latest(cls, limit: int = 20) -> List[Comment]:
        cursor = cls.col().find().sort("created_at", -1).limit(limit)
        return [Comment.from_mongo(d) for d in cursor]

    @classmethod
    def get_by_id(cls, oid: str) -> Optional[Comment]:
        doc = cls.col().find_one({"_id": ObjectId(oid)})
        return Comment.from_mongo(doc) if doc else None

    @classmethod
    def delete_by_id(cls, oid: str) -> bool:
        res = cls.col().delete_one({"_id": ObjectId(oid)})
        return res.deleted_count == 1

# Create your models here.
