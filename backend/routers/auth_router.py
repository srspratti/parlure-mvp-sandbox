"""Auth router: register, login, me, update me."""
from fastapi import APIRouter, Depends, HTTPException

import models
from models import UserRegister, UserLogin, UserPublic, UserUpdate, AuthResponse
from auth import hash_password, verify_password, create_token, get_current_user_id
from db import get_db, strip_mongo, get_user_doc

router = APIRouter(prefix="/api/auth", tags=["auth"])


async def _user_public(user_id: str) -> UserPublic:
    doc = await get_user_doc(user_id)
    return UserPublic(**doc)


@router.post("/register", response_model=AuthResponse)
async def register(body: UserRegister):
    db = get_db()
    existing = await db.users.find_one({"email": body.email.lower()})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    user = UserPublic(
        id=models.new_id(),
        email=body.email.lower(),
        name=body.name,
        role=body.role,
        dialect_preference=body.dialect_preference,
    )
    doc = user.model_dump()
    doc["hashed_password"] = hash_password(body.password)
    await db.users.insert_one(doc)
    token = create_token(user.id, user.email, user.role)
    return AuthResponse(token=token, user=user)


@router.post("/login", response_model=AuthResponse)
async def login(body: UserLogin):
    db = get_db()
    doc = await db.users.find_one({"email": body.email.lower()})
    if not doc or not verify_password(body.password, doc.get("hashed_password", "")):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    doc = strip_mongo(doc)
    doc.pop("hashed_password", None)
    user = UserPublic(**doc)
    token = create_token(user.id, user.email, user.role)
    return AuthResponse(token=token, user=user)


@router.get("/me", response_model=UserPublic)
async def me(user_id: str = Depends(get_current_user_id)):
    return await _user_public(user_id)


@router.patch("/me", response_model=UserPublic)
async def update_me(body: UserUpdate, user_id: str = Depends(get_current_user_id)):
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if updates:
        await get_db().users.update_one({"id": user_id}, {"$set": updates})
    return await _user_public(user_id)
