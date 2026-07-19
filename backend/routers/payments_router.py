"""Payments router: Stripe Checkout for paid private classes."""
import os
import stripe
import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from auth import get_current_user_id
from db import get_db, get_user_doc

logger = logging.getLogger("bonjour.payments")

stripe.api_key = os.environ.get("STRIPE_SECRET_KEY") or "sk_test_emergent"
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "")

router = APIRouter(prefix="/api/payments", tags=["payments"])


class PrivateClassCheckoutRequest(BaseModel):
    teacher_id: str
    topic: str
    requested_date: str
    duration_min: int = 60
    notes: Optional[str] = None
    origin_url: str  # from window.location.origin


@router.post("/private-class/checkout")
async def create_private_class_checkout(
    body: PrivateClassCheckoutRequest,
    user_id: str = Depends(get_current_user_id),
):
    """Create a Stripe Checkout session for a paid private class.

    The amount is computed server-side from the teacher's `hourly_rate`.
    A pending private-class doc + payment_transaction doc are inserted BEFORE redirect.
    """
    db = get_db()
    teacher = await db.users.find_one({"id": body.teacher_id})
    if not teacher or teacher.get("role") != "teacher":
        raise HTTPException(status_code=404, detail="Teacher not found")
    learner = await get_user_doc(user_id)

    hourly_rate = float(teacher.get("hourly_rate") or 0.0)
    if hourly_rate <= 0:
        raise HTTPException(status_code=400, detail="Teacher has not set an hourly rate")

    amount_cents = int(round(hourly_rate * (body.duration_min / 60.0) * 100))
    if amount_cents < 100:  # Stripe minimum ~$1
        raise HTTPException(status_code=400, detail="Computed amount too low")

    origin = body.origin_url.rstrip("/")
    success_url = f"{origin}/payment/success?session_id={{CHECKOUT_SESSION_ID}}"
    cancel_url = f"{origin}/payment/cancel"

    session = stripe.checkout.Session.create(
        line_items=[{
            "price_data": {
                "currency": "usd",
                "unit_amount": amount_cents,
                "product_data": {
                    "name": f"Cours privé avec {teacher['name']}",
                    "description": f"Sujet: {body.topic} · {body.duration_min} min",
                },
            },
            "quantity": 1,
        }],
        mode="payment",
        success_url=success_url,
        cancel_url=cancel_url,
        metadata={
            "kind": "private_class",
            "learner_id": user_id,
            "teacher_id": body.teacher_id,
            "topic": body.topic,
            "requested_date": body.requested_date,
            "duration_min": str(body.duration_min),
            "notes": (body.notes or "")[:400],
        },
    )

    await db.payment_transactions.insert_one({
        "session_id": session.id,
        "user_id": user_id,
        "kind": "private_class",
        "amount": amount_cents,
        "currency": "usd",
        "teacher_id": body.teacher_id,
        "meta": {
            "topic": body.topic,
            "requested_date": body.requested_date,
            "duration_min": body.duration_min,
            "notes": body.notes,
        },
        "status": "initiated",
        "payment_status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    })
    return {"checkout_url": session.url, "session_id": session.id}


@router.get("/status/{session_id}")
async def get_payment_status(session_id: str):
    """Unauthenticated status polling.

    Also flips the DB inline if Stripe reports paid but the webhook hasn't run yet.
    """
    db = get_db()
    record = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
    if not record:
        raise HTTPException(status_code=404, detail="Transaction not found")

    if record.get("payment_status") != "paid":
        try:
            s = stripe.checkout.Session.retrieve(session_id)
            if s.payment_status == "paid" or s.status == "complete":
                await _fulfill_paid(db, session_id, s)
                record = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
        except stripe.error.StripeError:
            pass

    return {
        "session_id": record["session_id"],
        "status": record["status"],
        "payment_status": record["payment_status"],
    }


async def _fulfill_paid(db, session_id: str, stripe_session) -> None:
    """Idempotent fulfilment: create the PrivateClass and flip payment_transaction to paid."""
    result = await db.payment_transactions.update_one(
        {"session_id": session_id, "payment_status": {"$ne": "paid"}},
        {"$set": {
            "status": "completed",
            "payment_status": "paid",
            "stripe_payment_intent_id": getattr(stripe_session, "payment_intent", None),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }},
    )
    if result.modified_count == 0:
        return  # already fulfilled

    tx = await db.payment_transactions.find_one({"session_id": session_id})
    if not tx or tx.get("kind") != "private_class":
        return

    # Create the private class in "requested" status, referencing this payment
    from models import PrivateClass  # local import to avoid circular
    learner = await db.users.find_one({"id": tx["user_id"]})
    teacher = await db.users.find_one({"id": tx["teacher_id"]})
    if not learner or not teacher:
        logger.warning("fulfill_paid: missing user for %s", session_id)
        return

    meta = tx.get("meta", {})
    pc = PrivateClass(
        learner_id=tx["user_id"],
        learner_name=learner["name"],
        teacher_id=tx["teacher_id"],
        teacher_name=teacher["name"],
        topic=meta.get("topic", ""),
        requested_date=meta.get("requested_date", ""),
        duration_min=int(meta.get("duration_min", 60)),
        notes=meta.get("notes"),
        price=tx["amount"] / 100.0,
    )
    doc = pc.model_dump()
    doc["payment_session_id"] = session_id
    doc["payment_status"] = "paid"
    await db.private_classes.insert_one(doc)


@router.post("/webhook", include_in_schema=False)
async def stripe_webhook(request: Request):
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")
    try:
        event = stripe.Webhook.construct_event(payload, sig, STRIPE_WEBHOOK_SECRET)
    except Exception as e:
        logger.warning("Stripe webhook signature failure: %s", e)
        raise HTTPException(status_code=400, detail="Invalid signature")

    db = get_db()
    obj = event["data"]["object"]
    t = event["type"]

    if t == "checkout.session.completed":
        await _fulfill_paid(db, obj["id"], stripe.checkout.Session.retrieve(obj["id"]))
    elif t == "checkout.session.async_payment_succeeded":
        await db.payment_transactions.update_one(
            {"session_id": obj["id"]},
            {"$set": {"payment_status": "paid", "updated_at": datetime.now(timezone.utc).isoformat()}},
        )
    elif t == "checkout.session.async_payment_failed":
        await db.payment_transactions.update_one(
            {"session_id": obj["id"]},
            {"$set": {"status": "failed", "payment_status": "failed", "updated_at": datetime.now(timezone.utc).isoformat()}},
        )
    elif t == "charge.refunded":
        await db.payment_transactions.update_one(
            {"stripe_payment_intent_id": obj.get("payment_intent")},
            {"$set": {"status": "refunded", "payment_status": "refunded", "updated_at": datetime.now(timezone.utc).isoformat()}},
        )

    return {"status": "ok"}
