"""Iteration 3 new-feature tests:
- PATCH /api/auth/me with hourly_rate + surfaces in /teachers
- Stripe checkout / status / webhook endpoints
- Certificate PDF (100% required)
- AI live-prompts (Claude) — one call only

Uses live preview backend + real Stripe test key + real Emergent LLM key.
"""
import os
import sys
import time
import uuid
import asyncio
from pathlib import Path
from datetime import datetime, timezone

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
API = f"{BASE_URL}/api"


# =========================================================================
# 1. hourly_rate round-trip via /auth/me and surfacing in /teachers
# =========================================================================
class TestHourlyRateOnUser:
    def test_patch_hourly_rate_persists(self, teacher_headers):
        # Set to 50 (matches seed credentials.md)
        r = requests.patch(f"{API}/auth/me", headers=teacher_headers,
                           json={"hourly_rate": 50}, timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["hourly_rate"] == 50.0

        # GET /auth/me
        me = requests.get(f"{API}/auth/me", headers=teacher_headers, timeout=30).json()
        assert me["hourly_rate"] == 50.0

    def test_hourly_rate_visible_in_teachers_list(self, teacher_headers):
        # Ensure Pierre has 50 (previous test may have set)
        requests.patch(f"{API}/auth/me", headers=teacher_headers,
                       json={"hourly_rate": 50}, timeout=30)
        r = requests.get(f"{API}/teachers", timeout=30)
        assert r.status_code == 200
        teachers = r.json()
        pierre = next((t for t in teachers if t.get("email") == "prof.pierre@bonjour.dev"), None)
        assert pierre is not None
        assert pierre.get("hourly_rate") == 50.0

    def test_hourly_rate_float_type(self, teacher_headers):
        r = requests.patch(f"{API}/auth/me", headers=teacher_headers,
                           json={"hourly_rate": 42.5}, timeout=30)
        assert r.status_code == 200
        assert r.json()["hourly_rate"] == 42.5
        # restore to 50 for downstream stripe test
        requests.patch(f"{API}/auth/me", headers=teacher_headers,
                       json={"hourly_rate": 50}, timeout=30)


# =========================================================================
# 2. Stripe checkout / status / webhook
# =========================================================================
@pytest.fixture(scope="module")
def freshly_registered_teacher_no_rate(http):
    """Register a brand-new teacher without setting hourly_rate."""
    email = f"TEST_teacher_norate_{int(time.time()*1000)}@bonjour.dev"
    r = requests.post(f"{API}/auth/register", json={
        "email": email, "password": "password123",
        "name": f"TEST NoRate {uuid.uuid4().hex[:4]}",
        "role": "teacher", "dialect_preference": "european",
    }, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()  # {token, user}


class TestStripeCheckout:
    def test_checkout_success_returns_stripe_url(self, learner_headers, teacher_headers, teacher_auth):
        # Ensure Pierre has rate=50
        requests.patch(f"{API}/auth/me", headers=teacher_headers,
                       json={"hourly_rate": 50}, timeout=30)
        teacher_id = teacher_auth["user"]["id"]
        payload = {
            "teacher_id": teacher_id,
            "topic": "TEST stripe conversation practice",
            "requested_date": "2026-03-15T10:00:00Z",
            "duration_min": 60,
            "origin_url": "https://example.com",
            "notes": "TEST_stripe",
        }
        r = requests.post(f"{API}/payments/private-class/checkout",
                          headers=learner_headers, json=payload, timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "checkout_url" in data
        assert data["checkout_url"].startswith("https://checkout.stripe.com/")
        assert "session_id" in data
        assert data["session_id"].startswith("cs_")
        pytest.STRIPE_SESSION_ID = data["session_id"]

    def test_checkout_400_when_teacher_no_rate(self, learner_headers, freshly_registered_teacher_no_rate):
        teacher_id = freshly_registered_teacher_no_rate["user"]["id"]
        r = requests.post(f"{API}/payments/private-class/checkout",
                          headers=learner_headers, json={
                              "teacher_id": teacher_id,
                              "topic": "TEST no rate",
                              "requested_date": "2026-03-15T10:00:00Z",
                              "duration_min": 60,
                              "origin_url": "https://example.com",
                          }, timeout=30)
        assert r.status_code == 400, r.text
        assert "rate" in r.json().get("detail", "").lower() or "hourly" in r.json().get("detail", "").lower()

    def test_checkout_404_unknown_teacher(self, learner_headers):
        r = requests.post(f"{API}/payments/private-class/checkout",
                          headers=learner_headers, json={
                              "teacher_id": "does-not-exist-xyz",
                              "topic": "TEST",
                              "requested_date": "2026-03-15T10:00:00Z",
                              "duration_min": 60,
                              "origin_url": "https://example.com",
                          }, timeout=30)
        assert r.status_code == 404

    def test_checkout_requires_auth(self, http):
        r = http.post(f"{API}/payments/private-class/checkout", json={
            "teacher_id": "any", "topic": "x", "requested_date": "2026-03-15T10:00:00Z",
            "duration_min": 60, "origin_url": "https://example.com",
        }, timeout=30)
        assert r.status_code == 401

    def test_status_endpoint_unauthenticated(self, http):
        session_id = getattr(pytest, "STRIPE_SESSION_ID", None)
        if not session_id:
            pytest.skip("No stripe session id from prior test")
        # No auth headers deliberately
        r = requests.get(f"{API}/payments/status/{session_id}", timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["session_id"] == session_id
        assert "status" in data
        assert "payment_status" in data
        # Should be pending/initiated since user did not complete Stripe UI
        assert data["payment_status"] in ("pending", "unpaid", "paid")
        assert data["status"] in ("initiated", "completed", "failed")

    def test_status_404_unknown_session(self):
        r = requests.get(f"{API}/payments/status/cs_test_does_not_exist_TEST_{uuid.uuid4().hex[:8]}",
                         timeout=30)
        assert r.status_code == 404

    def test_webhook_endpoint_exists_rejects_missing_signature(self):
        # Send a garbage body without a stripe-signature header — must 400
        r = requests.post(f"{API}/payments/webhook",
                          data=b'{"type":"checkout.session.completed"}',
                          headers={"Content-Type": "application/json"},
                          timeout=30)
        assert r.status_code == 400, f"Expected 400 (invalid signature), got {r.status_code} {r.text[:200]}"

    def test_webhook_endpoint_rejects_bad_signature(self):
        r = requests.post(f"{API}/payments/webhook",
                          data=b'{"type":"checkout.session.completed","id":"evt_bad"}',
                          headers={
                              "Content-Type": "application/json",
                              "stripe-signature": "t=123,v1=deadbeef",
                          },
                          timeout=30)
        assert r.status_code == 400


# =========================================================================
# 3. Certificate PDF
# =========================================================================
@pytest.fixture(scope="module")
def cert_course_setup(teacher_headers, learner_headers):
    """Create a course with 1 lesson, enroll learner, complete lesson → 100 % → cert available."""
    title = f"TEST Cert Course {uuid.uuid4().hex[:6]}"
    r = requests.post(f"{API}/courses", headers=teacher_headers, json={
        "title": title, "description": "cert test",
        "dialect": "european", "level": "A1",
    }, timeout=30)
    assert r.status_code == 200
    course = r.json()
    cid = course["id"]
    # Add 1 lesson
    lr = requests.post(f"{API}/courses/{cid}/lessons", headers=teacher_headers, json={
        "title": "TEST cert lesson", "content_md": "hi", "duration_min": 5,
    }, timeout=30)
    assert lr.status_code == 200
    lesson_id = lr.json()["id"]
    # Enroll learner
    er = requests.post(f"{API}/courses/{cid}/enroll", headers=learner_headers, timeout=30)
    assert er.status_code == 200
    return {"course_id": cid, "lesson_id": lesson_id}


class TestCertificate:
    def test_cert_400_when_progress_below_100(self, learner_headers, cert_course_setup):
        cid = cert_course_setup["course_id"]
        r = requests.get(f"{API}/certificate/{cid}", headers=learner_headers, timeout=30)
        assert r.status_code == 400, r.text

    def test_cert_400_when_not_enrolled(self, teacher_headers, cert_course_setup):
        cid = cert_course_setup["course_id"]
        r = requests.get(f"{API}/certificate/{cid}", headers=teacher_headers, timeout=30)
        assert r.status_code == 400

    def test_cert_404_when_course_unknown(self, learner_headers):
        r = requests.get(f"{API}/certificate/does-not-exist-xyz", headers=learner_headers, timeout=30)
        assert r.status_code == 404

    def test_cert_requires_auth(self):
        r = requests.get(f"{API}/certificate/any", timeout=30)
        assert r.status_code == 401

    def test_cert_pdf_returned_after_100(self, learner_headers, cert_course_setup):
        cid = cert_course_setup["course_id"]
        lesson_id = cert_course_setup["lesson_id"]
        # Complete the (only) lesson → progress = 100
        r = requests.post(f"{API}/courses/{cid}/lessons/{lesson_id}/complete",
                          headers=learner_headers, timeout=30)
        assert r.status_code == 200
        assert r.json()["progress_pct"] == 100.0

        # Fetch certificate
        cr = requests.get(f"{API}/certificate/{cid}", headers=learner_headers, timeout=30)
        assert cr.status_code == 200, cr.text
        assert cr.headers.get("content-type", "").startswith("application/pdf")
        body = cr.content
        assert body.startswith(b"%PDF-"), f"Body doesn't look like a PDF: first 20 bytes = {body[:20]!r}"
        # Sanity size check (real PDF ≥ 3 KB with the ReportLab content)
        assert len(body) > 2000, f"PDF too small: {len(body)} bytes"


# =========================================================================
# 4. AI live prompt-next (Claude via Emergent LLM key) — ONE call
# =========================================================================
@pytest.fixture(scope="module")
def ai_prompt_room(learner_headers):
    r = requests.post(f"{API}/practice/rooms", headers=learner_headers,
                      json={"duration_min": 5, "topic": "TEST voyage", "level": "A2", "dialect": "european"},
                      timeout=30)
    assert r.status_code == 200
    return r.json()


class TestAILivePrompt:
    def test_prompt_next_404_unknown_room(self, learner_headers):
        r = requests.post(f"{API}/practice/rooms/does-not-exist-xyz/prompt-next",
                          headers=learner_headers, timeout=30)
        assert r.status_code == 404

    def test_prompt_next_403_when_not_in_room(self, teacher_headers, ai_prompt_room):
        # Teacher is not host, not guest → 403
        r = requests.post(f"{API}/practice/rooms/{ai_prompt_room['id']}/prompt-next",
                          headers=teacher_headers, timeout=30)
        assert r.status_code == 403

    def test_prompt_next_returns_real_ai_output(self, learner_headers, ai_prompt_room):
        """Actual AI invocation — one shot to save credits."""
        r = requests.post(f"{API}/practice/rooms/{ai_prompt_room['id']}/prompt-next",
                          headers=learner_headers, timeout=90)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "prompt" in data
        assert "followups" in data
        assert isinstance(data["prompt"], str)
        assert len(data["prompt"].strip()) > 5, f"Prompt too short: {data['prompt']!r}"
        assert isinstance(data["followups"], list)
        # Fallback path also returns 3 followups when the model can't parse — either way check <=3, >=1
        assert 1 <= len(data["followups"]) <= 3
        for f in data["followups"]:
            assert isinstance(f, str)
            assert len(f.strip()) > 3

    def test_prompt_next_requires_auth(self, ai_prompt_room):
        r = requests.post(f"{API}/practice/rooms/{ai_prompt_room['id']}/prompt-next", timeout=30)
        assert r.status_code == 401
