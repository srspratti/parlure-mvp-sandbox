"""Practice router: rooms + WebRTC signaling WebSocket."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect

from models import PracticeRoom, PracticeRoomCreate
from auth import get_current_user_id
from db import get_db, strip_mongo, get_user_doc
from streak import bump_streak

router = APIRouter(prefix="/api/practice", tags=["practice"])


@router.post("/rooms", response_model=PracticeRoom)
async def create_practice_room(body: PracticeRoomCreate, user_id: str = Depends(get_current_user_id)):
    user = await get_user_doc(user_id)
    room = PracticeRoom(
        host_id=user_id,
        host_name=user["name"],
        duration_min=body.duration_min,
        topic=body.topic,
        level=body.level,
        dialect=body.dialect,
    )
    await get_db().practice_rooms.insert_one(room.model_dump())
    return room


@router.get("/rooms")
async def list_practice_rooms():
    docs = await get_db().practice_rooms.find(
        {"status": "open"}, {"_id": 0}
    ).sort("created_at", -1).limit(50).to_list(50)
    return docs


@router.get("/rooms/{room_id}")
async def get_practice_room(room_id: str):
    doc = await get_db().practice_rooms.find_one({"id": room_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Room not found")
    return doc


@router.post("/rooms/{room_id}/join")
async def join_practice_room(room_id: str, user_id: str = Depends(get_current_user_id)):
    db = get_db()
    room = await db.practice_rooms.find_one({"id": room_id})
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    if room["host_id"] == user_id:
        return strip_mongo(room)
    if room["status"] != "open" and room.get("guest_id") != user_id:
        raise HTTPException(status_code=400, detail="Room not available")
    user = await get_user_doc(user_id)
    await db.practice_rooms.update_one(
        {"id": room_id},
        {"$set": {
            "guest_id": user_id,
            "guest_name": user["name"],
            "status": "matched",
        }},
    )
    return await db.practice_rooms.find_one({"id": room_id}, {"_id": 0})


@router.post("/rooms/{room_id}/complete")
async def complete_practice_room(room_id: str, user_id: str = Depends(get_current_user_id)):
    db = get_db()
    room = await db.practice_rooms.find_one({"id": room_id})
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    if user_id not in (room["host_id"], room.get("guest_id")):
        raise HTTPException(status_code=403, detail="Not in room")
    await db.practice_rooms.update_one(
        {"id": room_id},
        {"$set": {"status": "completed", "ended_at": datetime.now(timezone.utc).isoformat()}},
    )
    xp_gained = min(room.get("duration_min", 10), 30)  # cap XP at 30
    for uid in [room["host_id"], room.get("guest_id")]:
        if uid:
            await db.users.update_one({"id": uid}, {"$inc": {"xp": xp_gained}})
            await bump_streak(uid)
    return {"ok": True, "xp_gained": xp_gained}


# ---------- WebRTC signaling ----------
class RoomChannel:
    def __init__(self):
        self.peers: dict[str, WebSocket] = {}

    async def add(self, peer_id: str, ws: WebSocket):
        self.peers[peer_id] = ws

    async def remove(self, peer_id: str):
        self.peers.pop(peer_id, None)

    async def broadcast(self, sender_id: str, message: dict):
        stale: list[str] = []
        for pid, ws in list(self.peers.items()):
            if pid == sender_id:
                continue
            try:
                await ws.send_json(message)
            except Exception:
                stale.append(pid)
        for pid in stale:
            self.peers.pop(pid, None)


_rooms: dict[str, RoomChannel] = {}


# NOTE: This WebSocket route is registered at app-level in server.py so it lives outside `/api`
# but with an explicit `/api/ws/...` path.
async def ws_signal_endpoint(websocket: WebSocket, room_id: str, peer_id: str, name: str = ""):
    await websocket.accept()
    channel = _rooms.setdefault(room_id, RoomChannel())
    await channel.add(peer_id, websocket)
    await channel.broadcast(peer_id, {"type": "peer-joined", "peer_id": peer_id, "name": name})
    existing = [pid for pid in channel.peers.keys() if pid != peer_id]
    await websocket.send_json({"type": "peers", "peers": existing})
    try:
        while True:
            msg = await websocket.receive_json()
            msg["from"] = peer_id
            target = msg.get("to")
            if target and target in channel.peers:
                try:
                    await channel.peers[target].send_json(msg)
                except Exception:
                    pass
            else:
                await channel.broadcast(peer_id, msg)
    except WebSocketDisconnect:
        pass
    finally:
        await channel.remove(peer_id)
        await channel.broadcast(peer_id, {"type": "peer-left", "peer_id": peer_id})
        if not channel.peers:
            _rooms.pop(room_id, None)
