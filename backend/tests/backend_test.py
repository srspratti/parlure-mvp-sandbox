"""End-to-end API tests for Bonjour LMS backend.

Covers: auth, courses (incl. AI-generate), enrollment, lessons,
flashcards (incl. SM-2 and AI-generate), AI exercises, AI conversation SSE,
practice rooms, private classes, teachers, stats/leaderboard/badges, WS signaling.

AI tests are marked 'ai' and each generative endpoint is called ONCE to save credits.
"""
import os
import json
import time
import uuid
import asyncio
import requests
import pytest


BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://polyglot-hub-230.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"


# ==================== Health ====================
class TestHealth:
    def test_root(self, http):
        r = http.get(f"{API}/", timeout=10)
        assert r.status_code == 200
        data = r.json()
        assert data["service"] == "Bonjour LMS"
        assert data["status"] == "ok"


# ==================== Auth ====================
class TestAuth:
    def test_register_new_user(self, http, unique_email):
        payload = {
            "email": unique_email,
            "password": "password123",
            "name": "TEST User",
            "role": "learner",
            "dialect_preference": "both",
        }
        r = http.post(f"{API}/auth/register", json=payload, timeout=15)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "token" in data and isinstance(data["token"], str) and len(data["token"]) > 10
        assert data["user"]["email"] == unique_email.lower()
        assert data["user"]["role"] == "learner"
        assert data["user"]["xp"] == 0

    def test_register_duplicate(self, http):
        # Marie already exists from seed
        r = http.post(f"{API}/auth/register", json={
            "email": "test.learner@bonjour.dev",
            "password": "password123",
            "name": "Marie Dubois",
            "role": "learner",
        }, timeout=15)
        assert r.status_code == 400

    def test_login_learner(self, learner_auth):
        assert "token" in learner_auth
        assert learner_auth["user"]["role"] == "learner"
        assert learner_auth["user"]["email"] == "test.learner@bonjour.dev"

    def test_login_teacher(self, teacher_auth):
        assert teacher_auth["user"]["role"] == "teacher"

    def test_login_invalid(self, http):
        r = http.post(f"{API}/auth/login", json={
            "email": "test.learner@bonjour.dev",
            "password": "wrongpass",
        }, timeout=15)
        assert r.status_code == 401

    def test_me_requires_token(self, http):
        r = http.get(f"{API}/auth/me", timeout=15)
        assert r.status_code == 401

    def test_me_returns_user(self, learner_headers):
        r = requests.get(f"{API}/auth/me", headers=learner_headers, timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert data["email"] == "test.learner@bonjour.dev"
        assert data["role"] == "learner"

    def test_patch_me(self, learner_headers):
        new_bio = f"TEST bio {int(time.time())}"
        r = requests.patch(f"{API}/auth/me", headers=learner_headers,
                           json={"bio": new_bio, "dialect_preference": "quebec", "level": "A2"}, timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert data["bio"] == new_bio
        assert data["dialect_preference"] == "quebec"
        assert data["level"] == "A2"
        # verify persisted via GET
        r2 = requests.get(f"{API}/auth/me", headers=learner_headers, timeout=15)
        assert r2.json()["bio"] == new_bio


# ==================== Courses ====================
class TestCourses:
    def test_list_courses_anonymous(self, http):
        r = http.get(f"{API}/courses", timeout=15)
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_list_courses_filter(self, http):
        r = http.get(f"{API}/courses?level=A1&limit=5", timeout=15)
        assert r.status_code == 200
        for c in r.json():
            assert c["level"] == "A1"

    def test_get_course_not_found(self, http):
        r = http.get(f"{API}/courses/does-not-exist-xyz", timeout=15)
        assert r.status_code == 404

    def test_learner_cannot_create_course(self, learner_headers):
        r = requests.post(f"{API}/courses", headers=learner_headers, json={
            "title": "TEST course by learner",
            "description": "should be blocked",
        }, timeout=15)
        assert r.status_code == 403

    def test_teacher_create_manual_course(self, teacher_headers):
        title = f"TEST Manual Course {uuid.uuid4().hex[:6]}"
        r = requests.post(f"{API}/courses", headers=teacher_headers, json={
            "title": title,
            "description": "manual course",
            "dialect": "european",
            "level": "A1",
            "topics": ["greetings"],
            "tags": ["test"],
        }, timeout=15)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["title"] == title
        assert data["teacher_name"] == "Pierre Lefevre"
        pytest.MANUAL_COURSE_ID = data["id"]
        # verify persisted
        r2 = requests.get(f"{API}/courses/{data['id']}", timeout=15)
        assert r2.status_code == 200
        assert r2.json()["title"] == title


# ==================== AI (Claude Sonnet 4.5) ====================
class TestAI:
    """One-shot AI tests — each generative endpoint called once."""

    def test_ai_generate_course(self, teacher_headers):
        title = f"TEST AI Course {uuid.uuid4().hex[:6]}"
        payload = {
            "title": title,
            "description": "A short AI-generated test course",
            "dialect": "european",
            "level": "A1",
            "topics": ["greetings", "numbers"],
            "lessons_count": 2,
        }
        r = requests.post(f"{API}/courses/ai-generate", headers=teacher_headers,
                          json=payload, timeout=180)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["title"] == title
        assert data["is_ai_generated"] is True
        assert isinstance(data.get("lessons"), list)
        assert len(data["lessons"]) >= 1, f"No lessons generated: {data}"
        first = data["lessons"][0]
        assert first.get("title")
        # Real output check: content_md should be non-trivial
        assert len(first.get("content_md", "")) > 30, f"content_md too short: {first}"
        assert isinstance(first.get("vocabulary"), list) and len(first["vocabulary"]) >= 1
        assert isinstance(first.get("exercises"), list) and len(first["exercises"]) >= 1
        pytest.AI_COURSE_ID = data["id"]
        pytest.AI_COURSE_LESSON_ID = data["lessons"][0]["id"]

    def test_ai_flashcards_generate(self, learner_headers):
        r = requests.post(f"{API}/flashcards/ai-generate", headers=learner_headers,
                          json={"topic": "TEST food vocabulary", "level": "A1", "count": 5},
                          timeout=120)
        assert r.status_code == 200, r.text
        cards = r.json()
        assert isinstance(cards, list)
        assert len(cards) >= 1, f"No flashcards generated: {cards}"
        for c in cards:
            assert c.get("front") and c.get("back")
        pytest.AI_FLASHCARD_ID = cards[0]["id"]

    def test_ai_exercises_generate(self, learner_headers):
        r = requests.post(f"{API}/ai/exercises", headers=learner_headers,
                          json={"topic": "TEST basic greetings", "level": "A1", "count": 3},
                          timeout=120)
        assert r.status_code == 200, r.text
        ex = r.json()
        assert isinstance(ex, list)
        assert len(ex) >= 1, f"No exercises returned: {ex}"
        for e in ex:
            assert e.get("kind") and e.get("prompt") and e.get("answer")

    def test_ai_conversation_sse(self, learner_headers):
        """POST /api/ai/conversation returns SSE stream. Verify real French output + [EN] block."""
        headers = dict(learner_headers)
        headers["Accept"] = "text/event-stream"
        text_accum = []
        done_seen = False
        error_seen = False
        with requests.post(f"{API}/ai/conversation", headers=headers, stream=True, timeout=60, json={
            "text": "Bonjour Amélie, comment ça va aujourd'hui ?",
            "session_id": f"TEST-{uuid.uuid4().hex[:6]}",
            "dialect": "european",
            "level": "A1",
        }) as resp:
            assert resp.status_code == 200
            assert "text/event-stream" in resp.headers.get("content-type", "")
            start = time.time()
            for line in resp.iter_lines(decode_unicode=True):
                if time.time() - start > 55:
                    break
                if not line:
                    continue
                if line.startswith("data: "):
                    payload_str = line[len("data: "):]
                    try:
                        obj = json.loads(payload_str)
                    except Exception:
                        continue
                    if "text" in obj:
                        text_accum.append(obj["text"])
                    if obj.get("done"):
                        done_seen = True
                        break
                    if "error" in obj:
                        error_seen = True
                        break

        full = "".join(text_accum)
        assert not error_seen, f"AI conversation error: {full}"
        assert done_seen, f"Stream did not complete. Received: {full!r}"
        assert len(full) > 20, f"Stream returned too little content: {full!r}"
        # System prompt asks Amélie to include [EN] translation
        assert "[EN]" in full, f"Missing [EN] translation block in output: {full!r}"


# ==================== Enrollment & Lessons ====================
class TestEnrollment:
    """These tests are worker-isolated: they discover a course with lessons directly."""

    def _find_course_with_lessons(self):
        # Query published courses and find one with at least one lesson (AI-generated ones have lessons)
        r = requests.get(f"{API}/courses?limit=50", timeout=15)
        assert r.status_code == 200
        for c in r.json():
            # need to fetch full course to see lessons
            full = requests.get(f"{API}/courses/{c['id']}", timeout=15).json()
            if full.get("lessons") and len(full["lessons"]) > 0:
                return full
        return None

    def test_enroll_learner(self, learner_headers):
        course = self._find_course_with_lessons()
        if not course:
            pytest.skip("No course with lessons available")
        course_id = course["id"]
        r = requests.post(f"{API}/courses/{course_id}/enroll", headers=learner_headers, timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert data["course_id"] == course_id
        # Idempotent
        r2 = requests.post(f"{API}/courses/{course_id}/enroll", headers=learner_headers, timeout=15)
        assert r2.status_code == 200
        assert r2.json()["course_id"] == course_id

    def test_my_enrollments(self, learner_headers):
        r = requests.get(f"{API}/enrollments/my", headers=learner_headers, timeout=15)
        assert r.status_code == 200
        assert isinstance(r.json(), list)
        assert len(r.json()) >= 1

    def test_complete_lesson(self, learner_headers):
        course = self._find_course_with_lessons()
        if not course:
            pytest.skip("No course with lessons")
        course_id = course["id"]
        lesson_id = course["lessons"][0]["id"]
        # Ensure enrolled
        requests.post(f"{API}/courses/{course_id}/enroll", headers=learner_headers, timeout=15)
        me_before = requests.get(f"{API}/auth/me", headers=learner_headers, timeout=15).json()
        r = requests.post(
            f"{API}/courses/{course_id}/lessons/{lesson_id}/complete",
            headers=learner_headers, timeout=15,
        )
        assert r.status_code == 200
        data = r.json()
        assert data["progress_pct"] > 0
        assert lesson_id in data["completed"]
        me_after = requests.get(f"{API}/auth/me", headers=learner_headers, timeout=15).json()
        # XP may not increase if lesson was already completed (idempotent case)
        assert me_after["xp"] >= me_before["xp"]

    def test_complete_lesson_not_enrolled(self, teacher_headers):
        course = self._find_course_with_lessons()
        if not course:
            pytest.skip("No course")
        course_id = course["id"]
        lesson_id = course["lessons"][0]["id"]
        r = requests.post(
            f"{API}/courses/{course_id}/lessons/{lesson_id}/complete",
            headers=teacher_headers, timeout=15,
        )
        assert r.status_code == 400


# ==================== Flashcards (SM-2) ====================
class TestFlashcards:
    def test_create_flashcard(self, learner_headers):
        r = requests.post(f"{API}/flashcards", headers=learner_headers,
                          json={"front": "TEST bonjour", "back": "hello", "example": "Bonjour!"}, timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert data["front"] == "TEST bonjour"
        assert data["ef"] == 2.5
        pytest.MANUAL_FLASHCARD_ID = data["id"]

    def test_get_all(self, learner_headers):
        r = requests.get(f"{API}/flashcards/all", headers=learner_headers, timeout=15)
        assert r.status_code == 200
        assert isinstance(r.json(), list)
        assert len(r.json()) >= 1

    def test_get_due(self, learner_headers):
        r = requests.get(f"{API}/flashcards/due", headers=learner_headers, timeout=15)
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_review_flashcard(self, learner_headers):
        card_id = getattr(pytest, "MANUAL_FLASHCARD_ID", None)
        if not card_id:
            pytest.skip("No card")
        r = requests.post(f"{API}/flashcards/{card_id}/review",
                          headers=learner_headers, json={"quality": 5}, timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert data["repetitions"] == 1
        assert data["interval"] == 1
        assert data["ef"] >= 2.5
        assert "next_due" in data


# ==================== Practice Rooms ====================
class TestPractice:
    def test_create_room(self, learner_headers):
        r = requests.post(f"{API}/practice/rooms", headers=learner_headers,
                          json={"duration_min": 5, "topic": "TEST practice", "level": "A1", "dialect": "both"},
                          timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert data["host_name"] == "Marie Dubois"
        assert data["status"] == "open"
        pytest.PRACTICE_ROOM_ID = data["id"]

    def test_list_rooms(self, http):
        r = http.get(f"{API}/practice/rooms", timeout=15)
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_get_room(self, http):
        room_id = getattr(pytest, "PRACTICE_ROOM_ID", None)
        if not room_id:
            pytest.skip("No room")
        r = http.get(f"{API}/practice/rooms/{room_id}", timeout=15)
        assert r.status_code == 200
        assert r.json()["id"] == room_id

    def test_join_room_by_teacher(self, teacher_headers):
        room_id = getattr(pytest, "PRACTICE_ROOM_ID", None)
        if not room_id:
            pytest.skip("No room")
        r = requests.post(f"{API}/practice/rooms/{room_id}/join",
                          headers=teacher_headers, timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert data["guest_name"] == "Pierre Lefevre"
        assert data["status"] == "matched"

    def test_host_cannot_become_guest(self, learner_headers):
        room_id = getattr(pytest, "PRACTICE_ROOM_ID", None)
        if not room_id:
            pytest.skip("No room")
        # Host joining their own room should just return the room without becoming guest
        r = requests.post(f"{API}/practice/rooms/{room_id}/join",
                          headers=learner_headers, timeout=15)
        assert r.status_code == 200
        data = r.json()
        # host should NOT become guest
        assert data["host_name"] == "Marie Dubois"

    def test_complete_room(self, learner_headers):
        room_id = getattr(pytest, "PRACTICE_ROOM_ID", None)
        if not room_id:
            pytest.skip("No room")
        r = requests.post(f"{API}/practice/rooms/{room_id}/complete",
                          headers=learner_headers, timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is True
        assert data["xp_gained"] == 5


# ==================== Teachers & Private classes ====================
class TestPrivateClass:
    def test_list_teachers(self, http):
        r = http.get(f"{API}/teachers", timeout=15)
        assert r.status_code == 200
        teachers = r.json()
        assert any(t.get("email") == "prof.pierre@bonjour.dev" for t in teachers)
        for t in teachers:
            assert "hashed_password" not in t

    def test_request_private_class(self, learner_headers, teacher_auth):
        teacher_id = teacher_auth["user"]["id"]
        r = requests.post(f"{API}/private-classes", headers=learner_headers, json={
            "teacher_id": teacher_id,
            "topic": "TEST conversation practice",
            "requested_date": "2026-02-01T10:00:00Z",
            "duration_min": 60,
            "notes": "TEST",
        }, timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "requested"
        pytest.PC_ID = data["id"]

    def test_my_private_classes(self, learner_headers):
        r = requests.get(f"{API}/private-classes/my", headers=learner_headers, timeout=15)
        assert r.status_code == 200
        assert any(p["id"] == getattr(pytest, "PC_ID", "") for p in r.json())

    def test_accept_private_class(self, teacher_headers):
        pc_id = getattr(pytest, "PC_ID", None)
        if not pc_id:
            pytest.skip("No pc")
        r = requests.post(f"{API}/private-classes/{pc_id}/accept",
                          headers=teacher_headers, timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "accepted"
        assert data["meeting_room_id"]

    def test_decline_wrong_teacher(self, learner_headers):
        pc_id = getattr(pytest, "PC_ID", None)
        if not pc_id:
            pytest.skip("No pc")
        # Learner is not the teacher — should be 403
        r = requests.post(f"{API}/private-classes/{pc_id}/decline",
                          headers=learner_headers, timeout=15)
        assert r.status_code == 403


# ==================== Stats / Leaderboard / Badges ====================
class TestGamification:
    def test_my_stats(self, learner_headers):
        r = requests.get(f"{API}/me/stats", headers=learner_headers, timeout=15)
        assert r.status_code == 200
        s = r.json()
        for k in ("xp", "streak", "level", "total_lessons_completed", "total_practice_minutes", "total_flashcards_reviewed", "badges"):
            assert k in s
        assert isinstance(s["badges"], list)

    def test_leaderboard(self, http):
        r = http.get(f"{API}/leaderboard?limit=10", timeout=15)
        assert r.status_code == 200
        arr = r.json()
        assert isinstance(arr, list)
        for u in arr:
            assert "hashed_password" not in u

    def test_all_badges(self, http):
        r = http.get(f"{API}/badges/all", timeout=15)
        assert r.status_code == 200
        badges = r.json()
        assert len(badges) == 8
        ids = {b["id"] for b in badges}
        assert {"first_lesson", "week_streak", "cent_xp", "polyglot"} <= ids


# ==================== WebSocket signaling ====================
class TestWSSignal:
    def test_ws_connect_and_peers(self, learner_auth, teacher_auth):
        try:
            import websockets  # noqa
        except ImportError:
            pytest.skip("websockets library not installed")

        room_id = f"TEST-room-{uuid.uuid4().hex[:6]}"
        ws_base = BASE_URL.replace("https://", "wss://").replace("http://", "ws://")
        url_a = f"{ws_base}/api/ws/signal/{room_id}?peer_id=peerA&name=Alice"
        url_b = f"{ws_base}/api/ws/signal/{room_id}?peer_id=peerB&name=Bob"

        async def run():
            import websockets
            async with websockets.connect(url_a) as ws_a:
                # First peer receives 'peers' message with empty list
                msg = json.loads(await asyncio.wait_for(ws_a.recv(), timeout=10))
                assert msg["type"] == "peers"
                assert msg["peers"] == []
                async with websockets.connect(url_b) as ws_b:
                    # B receives peers list with [peerA]
                    msg_b = json.loads(await asyncio.wait_for(ws_b.recv(), timeout=10))
                    assert msg_b["type"] == "peers"
                    assert "peerA" in msg_b["peers"]
                    # A receives peer-joined
                    joined = json.loads(await asyncio.wait_for(ws_a.recv(), timeout=10))
                    assert joined["type"] == "peer-joined"
                    assert joined["peer_id"] == "peerB"
                    # A sends offer to B
                    await ws_a.send(json.dumps({"type": "offer", "to": "peerB", "sdp": "TEST-SDP"}))
                    got = json.loads(await asyncio.wait_for(ws_b.recv(), timeout=10))
                    assert got["type"] == "offer"
                    assert got["from"] == "peerA"
                    assert got["sdp"] == "TEST-SDP"

        asyncio.run(run())
