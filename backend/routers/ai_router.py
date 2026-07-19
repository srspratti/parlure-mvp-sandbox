"""AI router: exercises + streaming conversation partner."""
import json
import logging
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from models import AIChatMessage, AIExerciseRequest
from auth import get_current_user_id
from ai_service import generate_exercises, conversation_partner_stream
from streak import bump_streak

logger = logging.getLogger("bonjour.ai")

router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.post("/exercises")
async def ai_exercises(body: AIExerciseRequest, user_id: str = Depends(get_current_user_id)):
    return await generate_exercises(body.topic, body.level, body.count)


@router.post("/conversation")
async def ai_conversation(body: AIChatMessage, user_id: str = Depends(get_current_user_id)):
    session_id = body.session_id or f"conv-{user_id}"

    async def gen():
        try:
            async for chunk in conversation_partner_stream(
                session_id=session_id,
                user_text=body.text,
                dialect=body.dialect,
                level=body.level,
            ):
                yield f"data: {json.dumps({'text': chunk})}\n\n"
            # Chat counts as activity → bump streak
            try:
                await bump_streak(user_id)
            except Exception:
                logger.exception("bump_streak failed")
            yield f"data: {json.dumps({'done': True})}\n\n"
        except Exception as e:
            logger.exception("AI conversation error")
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
