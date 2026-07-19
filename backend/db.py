"""Shared MongoDB client + tiny helpers used by every router."""
import os
from typing import Optional
from fastapi import HTTPException
from motor.motor_asyncio import AsyncIOMotorClient

_client: Optional[AsyncIOMotorClient] = None


def get_client() -> AsyncIOMotorClient:
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(os.environ["MONGO_URL"])
    return _client


def get_db():
    return get_client()[os.environ["DB_NAME"]]


def strip_mongo(doc: dict) -> dict:
    if doc and "_id" in doc:
        doc.pop("_id", None)
    return doc


async def get_user_doc(user_id: str) -> dict:
    db = get_db()
    doc = await db.users.find_one({"id": user_id})
    if not doc:
        raise HTTPException(status_code=404, detail="User not found")
    return strip_mongo(doc)


async def close_client():
    global _client
    if _client is not None:
        _client.close()
        _client = None
