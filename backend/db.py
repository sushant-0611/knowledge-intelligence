"""Storage layer: MongoDB when available, in-memory fallback otherwise.

The rest of the app only talks to Store, so both modes behave the same.
"""
from __future__ import annotations

import copy
import threading
import uuid
from typing import Any

from . import config

try:
    from pymongo import MongoClient
    from pymongo.errors import PyMongoError
except Exception:  # pymongo not installed
    MongoClient = None
    PyMongoError = Exception


def _stringify(doc: dict[str, Any]) -> dict[str, Any]:
    out = dict(doc)
    out["_id"] = str(out["_id"])
    return out


class Store:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._memory: dict[str, list[dict[str, Any]]] = {}
        self.mode = "memory"
        self.note = ""
        uri = config.MONGODB_URI.strip()
        if uri.lower() in {"", "memory", "none", "off"} or MongoClient is None:
            self.note = "MongoDB disabled, using in-memory store"
            return
        try:
            client = MongoClient(
                uri,
                serverSelectionTimeoutMS=config.MONGODB_TIMEOUT_MS,
                connectTimeoutMS=config.MONGODB_TIMEOUT_MS,
            )
            client.admin.command("ping")
            self._db = client[config.MONGODB_DB]
            self.mode = "mongodb"
        except Exception as exc:  # server not reachable
            self.note = f"MongoDB unreachable ({type(exc).__name__}), using in-memory store"

    # -- helpers ---------------------------------------------------------
    def _coll(self, name: str):
        return self._db[name]

    def _mem(self, name: str) -> list[dict[str, Any]]:
        return self._memory.setdefault(name, [])

    # -- public API ------------------------------------------------------
    def insert(self, coll: str, doc: dict[str, Any]) -> str:
        doc = dict(doc)
        if self.mode == "mongodb":
            result = self._coll(coll).insert_one(doc)
            return str(result.inserted_id)
        doc["_id"] = uuid.uuid4().hex
        with self._lock:
            self._mem(coll).append(doc)
        return doc["_id"]

    def find(self, coll: str, limit: int = 2000) -> list[dict[str, Any]]:
        if self.mode == "mongodb":
            return [_stringify(d) for d in self._coll(coll).find().limit(limit)]
        with self._lock:
            return [copy.deepcopy(d) for d in self._mem(coll)[:limit]]

    def get(self, coll: str, doc_id: str) -> dict[str, Any] | None:
        if self.mode == "mongodb":
            from bson import ObjectId
            from bson.errors import InvalidId

            try:
                oid = ObjectId(doc_id)
            except (InvalidId, TypeError):
                return None
            doc = self._coll(coll).find_one({"_id": oid})
            return _stringify(doc) if doc else None
        with self._lock:
            for doc in self._mem(coll):
                if doc["_id"] == doc_id:
                    return copy.deepcopy(doc)
        return None

    def update(self, coll: str, doc_id: str, changes: dict[str, Any]) -> bool:
        changes = dict(changes)
        changes.pop("_id", None)
        if self.mode == "mongodb":
            from bson import ObjectId
            from bson.errors import InvalidId

            try:
                oid = ObjectId(doc_id)
            except (InvalidId, TypeError):
                return False
            result = self._coll(coll).update_one({"_id": oid}, {"$set": changes})
            return result.matched_count > 0
        with self._lock:
            for doc in self._mem(coll):
                if doc["_id"] == doc_id:
                    doc.update(changes)
                    return True
        return False

    def delete(self, coll: str, doc_id: str) -> bool:
        if self.mode == "mongodb":
            from bson import ObjectId
            from bson.errors import InvalidId

            try:
                oid = ObjectId(doc_id)
            except (InvalidId, TypeError):
                return False
            return self._coll(coll).delete_one({"_id": oid}).deleted_count > 0
        with self._lock:
            docs = self._mem(coll)
            for index, doc in enumerate(docs):
                if doc["_id"] == doc_id:
                    docs.pop(index)
                    return True
        return False

    def count(self, coll: str) -> int:
        if self.mode == "mongodb":
            return self._coll(coll).count_documents({})
        with self._lock:
            return len(self._mem(coll))
