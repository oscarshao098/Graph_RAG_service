from pymongo import MongoClient
from django.conf import settings

_client: MongoClient | None = None
_db = None

def get_db():
    global _client, _db

    if _db is None:
        _client = MongoClient(
            settings.MONGO_URI,
            serverSelectionTimeoutMS=getattr(settings, "MONGO_SERVER_SELECTION_TIMEOUT_MS", 3000),
            connectTimeoutMS=getattr(settings, "MONGO_CONNECT_TIMEOUT_MS", 3000),
            socketTimeoutMS=getattr(settings, "MONGO_SOCKET_TIMEOUT_MS", 10000),
        )
        _db = _client[settings.MONGO_DB_NAME]

        # Optional but highly recommended: fail fast if Mongo is unreachable
        if getattr(settings, "MONGO_PING_ON_STARTUP", True):
            _client.admin.command("ping")

    return _db

def get_collection(name: str):
    return get_db()[name]
