"""Private classes router."""
from fastapi import APIRouter, Depends, HTTPException

from models import PrivateClass, PrivateClassRequest, PracticeRoom
from auth import get_current_user_id
from db import get_db, get_user_doc

router = APIRouter(prefix="/api/private-classes", tags=["private-classes"])


@router.post("", response_model=PrivateClass)
async def request_private_class(body: PrivateClassRequest, user_id: str = Depends(get_current_user_id)):
    db = get_db()
    learner = await get_user_doc(user_id)
    teacher = await db.users.find_one({"id": body.teacher_id})
    if not teacher or teacher.get("role") != "teacher":
        raise HTTPException(status_code=404, detail="Teacher not found")
    pc = PrivateClass(
        learner_id=user_id,
        learner_name=learner["name"],
        teacher_id=body.teacher_id,
        teacher_name=teacher["name"],
        topic=body.topic,
        requested_date=body.requested_date,
        duration_min=body.duration_min,
        notes=body.notes,
    )
    await db.private_classes.insert_one(pc.model_dump())
    return pc


@router.get("/my")
async def my_private_classes(user_id: str = Depends(get_current_user_id)):
    docs = await get_db().private_classes.find(
        {"$or": [{"learner_id": user_id}, {"teacher_id": user_id}]},
        {"_id": 0},
    ).sort("created_at", -1).to_list(200)
    return docs


@router.post("/{pc_id}/accept")
async def accept_private_class(pc_id: str, user_id: str = Depends(get_current_user_id)):
    db = get_db()
    pc = await db.private_classes.find_one({"id": pc_id})
    if not pc:
        raise HTTPException(status_code=404, detail="Not found")
    if pc["teacher_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not your class")
    room = PracticeRoom(
        host_id=pc["teacher_id"],
        host_name=pc["teacher_name"],
        guest_id=pc["learner_id"],
        guest_name=pc["learner_name"],
        duration_min=pc.get("duration_min", 60),
        topic=pc["topic"],
        status="matched",
    )
    await db.practice_rooms.insert_one(room.model_dump())
    await db.private_classes.update_one(
        {"id": pc_id},
        {"$set": {"status": "accepted", "meeting_room_id": room.id}},
    )
    return await db.private_classes.find_one({"id": pc_id}, {"_id": 0})


@router.post("/{pc_id}/decline")
async def decline_private_class(pc_id: str, user_id: str = Depends(get_current_user_id)):
    db = get_db()
    pc = await db.private_classes.find_one({"id": pc_id})
    if not pc or pc["teacher_id"] != user_id:
        raise HTTPException(status_code=403, detail="Not allowed")
    await db.private_classes.update_one({"id": pc_id}, {"$set": {"status": "declined"}})
    return {"ok": True}
