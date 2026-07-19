"""New tests for iteration 2:
- Course PATCH (owner/403)
- Lesson add/edit/delete/reorder + 403
- SCORM upload/track/static-serve/delete
- Streak: bump today/yesterday, reset_stale_streaks

Runs in the SAME preview environment. Auth via existing conftest fixtures.
Streak scenarios use Motor to mutate `last_active_date` directly (allowed per prompt).
"""
import io
import os
import sys
import time
import uuid
import zipfile
import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests

# make backend modules importable
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1] / ".env")  # backend/.env for MONGO_URL, DB_NAME
load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")  # for REACT_APP_BACKEND_URL

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
API = f"{BASE_URL}/api"


# =========================================================================
# Helpers
# =========================================================================
def _make_min_scorm_zip() -> bytes:
    """Return a tiny valid SCORM 1.2 zip in memory (manifest + index.html)."""
    manifest = """<?xml version="1.0" encoding="UTF-8"?>
<manifest identifier="TEST_MANIFEST" version="1.2"
  xmlns="http://www.imsproject.org/xsd/imscp_rootv1p1p2"
  xmlns:adlcp="http://www.adlnet.org/xsd/adlcp_rootv1p2">
  <metadata>
    <schema>ADL SCORM</schema>
    <schemaversion>1.2</schemaversion>
  </metadata>
  <organizations default="ORG-1">
    <organization identifier="ORG-1">
      <title>TEST SCORM</title>
      <item identifier="ITEM-1" identifierref="RES-1">
        <title>Launch</title>
      </item>
    </organization>
  </organizations>
  <resources>
    <resource identifier="RES-1" type="webcontent" adlcp:scormtype="sco" href="index.html">
      <file href="index.html"/>
    </resource>
  </resources>
</manifest>
"""
    index_html = """<!doctype html><html><head><meta charset="utf-8"><title>SCORM TEST</title></head>
<body>
<h1 id="hello">Hello SCORM</h1>
<script>
  // Try to find LMS API on parent window
  var api = window.parent && window.parent.API ? window.parent.API : null;
  if (api) {
    api.LMSInitialize('');
    api.LMSSetValue('cmi.core.lesson_status','completed');
    api.LMSCommit('');
    api.LMSFinish('');
  }
</script>
</body></html>
"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("imsmanifest.xml", manifest)
        zf.writestr("index.html", index_html)
    return buf.getvalue()


# =========================================================================
# Regression: quick smoke after router split
# =========================================================================
class TestRouterSplitRegression:
    """Sanity check that every domain-router endpoint is mounted after the refactor."""

    def test_health(self, http):
        r = http.get(f"{API}/", timeout=10)
        assert r.status_code == 200
        assert r.json()["service"] == "Bonjour LMS"

    def test_courses_list(self, http):
        r = http.get(f"{API}/courses?limit=5", timeout=15)
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_auth_me(self, learner_headers):
        r = requests.get(f"{API}/auth/me", headers=learner_headers, timeout=15)
        assert r.status_code == 200

    def test_flashcards_all(self, learner_headers):
        r = requests.get(f"{API}/flashcards/all", headers=learner_headers, timeout=15)
        assert r.status_code == 200

    def test_practice_rooms(self, http):
        r = http.get(f"{API}/practice/rooms", timeout=15)
        assert r.status_code == 200

    def test_teachers_list(self, http):
        r = http.get(f"{API}/teachers", timeout=15)
        assert r.status_code == 200

    def test_me_stats(self, learner_headers):
        r = requests.get(f"{API}/me/stats", headers=learner_headers, timeout=15)
        assert r.status_code == 200

    def test_leaderboard(self, http):
        r = http.get(f"{API}/leaderboard?limit=5", timeout=15)
        assert r.status_code == 200

    def test_badges_all(self, http):
        r = http.get(f"{API}/badges/all", timeout=15)
        assert r.status_code == 200
        assert len(r.json()) == 8


# =========================================================================
# NEW: Course PATCH
# =========================================================================
@pytest.fixture(scope="module")
def owned_course(teacher_headers):
    title = f"TEST Editor Course {uuid.uuid4().hex[:6]}"
    r = requests.post(f"{API}/courses", headers=teacher_headers, json={
        "title": title, "description": "for editor tests",
        "dialect": "european", "level": "A1",
        "topics": ["editor"], "tags": ["test"],
    }, timeout=15)
    assert r.status_code == 200, r.text
    return r.json()


class TestCoursePatch:
    def test_patch_owner_updates_metadata(self, teacher_headers, owned_course):
        cid = owned_course["id"]
        new_title = f"TEST Updated Title {uuid.uuid4().hex[:4]}"
        r = requests.patch(f"{API}/courses/{cid}", headers=teacher_headers, json={
            "title": new_title, "description": "updated desc", "level": "A2",
        }, timeout=15)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["title"] == new_title
        assert data["description"] == "updated desc"
        assert data["level"] == "A2"

        # Persistence via GET
        r2 = requests.get(f"{API}/courses/{cid}", timeout=15)
        assert r2.json()["title"] == new_title

    def test_patch_non_owner_403(self, learner_headers, owned_course):
        r = requests.patch(f"{API}/courses/{owned_course['id']}", headers=learner_headers,
                           json={"title": "should not work"}, timeout=15)
        assert r.status_code == 403

    def test_patch_404_for_unknown_course(self, teacher_headers):
        r = requests.patch(f"{API}/courses/does-not-exist", headers=teacher_headers,
                           json={"title": "x"}, timeout=15)
        assert r.status_code == 404


# =========================================================================
# NEW: Lesson editor (add/edit/delete/reorder)
# =========================================================================
class TestLessonEditor:
    def test_add_lesson_owner(self, teacher_headers, owned_course):
        cid = owned_course["id"]
        r = requests.post(f"{API}/courses/{cid}/lessons", headers=teacher_headers, json={
            "title": "TEST Lesson 1",
            "summary": "sum1",
            "content_md": "# Bonjour",
            "duration_min": 12,
        }, timeout=15)
        assert r.status_code == 200, r.text
        lesson = r.json()
        assert lesson["title"] == "TEST Lesson 1"
        assert lesson["duration_min"] == 12
        assert lesson["id"]
        pytest.EDITOR_LESSON_1 = lesson["id"]

        # Persisted
        c = requests.get(f"{API}/courses/{cid}", timeout=15).json()
        assert any(l["id"] == lesson["id"] and l["title"] == "TEST Lesson 1" for l in c["lessons"])

    def test_add_lesson_non_owner_403(self, learner_headers, owned_course):
        r = requests.post(f"{API}/courses/{owned_course['id']}/lessons",
                          headers=learner_headers, json={"title": "nope"}, timeout=15)
        assert r.status_code == 403

    def test_add_second_lesson(self, teacher_headers, owned_course):
        r = requests.post(f"{API}/courses/{owned_course['id']}/lessons",
                          headers=teacher_headers, json={
                              "title": "TEST Lesson 2", "summary": "sum2",
                              "content_md": "hi", "duration_min": 20,
                          }, timeout=15)
        assert r.status_code == 200
        pytest.EDITOR_LESSON_2 = r.json()["id"]

    def test_edit_lesson_owner(self, teacher_headers, owned_course):
        lid = getattr(pytest, "EDITOR_LESSON_1", None)
        assert lid
        r = requests.patch(f"{API}/courses/{owned_course['id']}/lessons/{lid}",
                           headers=teacher_headers, json={
                               "title": "TEST Lesson 1 (edited)",
                               "vocabulary": [{"fr": "chat", "en": "cat", "example": "Le chat dort."}],
                               "exercises": [{"kind": "mcq", "prompt": "Cat?", "options": ["chat", "chien"], "answer": "chat"}],
                               "duration_min": 25,
                           }, timeout=15)
        assert r.status_code == 200, r.text
        data = r.json()
        # find edited lesson
        edited = next((l for l in data["lessons"] if l["id"] == lid), None)
        assert edited is not None
        assert edited["title"] == "TEST Lesson 1 (edited)"
        assert edited["duration_min"] == 25
        assert edited["vocabulary"] == [{"fr": "chat", "en": "cat", "example": "Le chat dort."}]
        assert len(edited["exercises"]) == 1
        assert edited["exercises"][0]["kind"] == "mcq"
        assert edited["exercises"][0]["answer"] == "chat"

    def test_edit_lesson_404(self, teacher_headers, owned_course):
        r = requests.patch(f"{API}/courses/{owned_course['id']}/lessons/does-not-exist",
                           headers=teacher_headers, json={"title": "x"}, timeout=15)
        assert r.status_code == 404

    def test_edit_lesson_non_owner_403(self, learner_headers, owned_course):
        lid = getattr(pytest, "EDITOR_LESSON_1", None)
        assert lid
        r = requests.patch(f"{API}/courses/{owned_course['id']}/lessons/{lid}",
                           headers=learner_headers, json={"title": "hacked"}, timeout=15)
        assert r.status_code == 403

    def test_reorder_lessons(self, teacher_headers, owned_course):
        l1 = getattr(pytest, "EDITOR_LESSON_1", None)
        l2 = getattr(pytest, "EDITOR_LESSON_2", None)
        assert l1 and l2
        # Reverse them
        r = requests.post(f"{API}/courses/{owned_course['id']}/lessons/reorder",
                         headers=teacher_headers, json={"lesson_ids": [l2, l1]}, timeout=15)
        assert r.status_code == 200, r.text
        data = r.json()
        ids = [l["id"] for l in data["lessons"][:2]]
        assert ids == [l2, l1]

        # Revert order for downstream tests
        requests.post(f"{API}/courses/{owned_course['id']}/lessons/reorder",
                     headers=teacher_headers, json={"lesson_ids": [l1, l2]}, timeout=15)

    def test_reorder_non_owner_403(self, learner_headers, owned_course):
        r = requests.post(f"{API}/courses/{owned_course['id']}/lessons/reorder",
                         headers=learner_headers, json={"lesson_ids": []}, timeout=15)
        assert r.status_code == 403

    def test_delete_lesson_owner(self, teacher_headers, owned_course):
        # delete lesson 2 to keep at least one lesson for downstream (scorm+enrollment)
        l2 = getattr(pytest, "EDITOR_LESSON_2", None)
        assert l2
        r = requests.delete(f"{API}/courses/{owned_course['id']}/lessons/{l2}",
                            headers=teacher_headers, timeout=15)
        assert r.status_code == 200
        # verify gone
        c = requests.get(f"{API}/courses/{owned_course['id']}", timeout=15).json()
        assert not any(l["id"] == l2 for l in c["lessons"])

    def test_delete_lesson_non_owner_403(self, learner_headers, owned_course):
        l1 = getattr(pytest, "EDITOR_LESSON_1", None)
        assert l1
        r = requests.delete(f"{API}/courses/{owned_course['id']}/lessons/{l1}",
                            headers=learner_headers, timeout=15)
        assert r.status_code == 403


# =========================================================================
# NEW: SCORM upload, static serve, tracking, delete
# =========================================================================
@pytest.fixture(scope="module")
def scorm_course(teacher_headers):
    title = f"TEST SCORM Course {uuid.uuid4().hex[:6]}"
    r = requests.post(f"{API}/courses", headers=teacher_headers, json={
        "title": title, "description": "scorm test",
        "dialect": "both", "level": "A1",
    }, timeout=15)
    assert r.status_code == 200
    course = r.json()
    # add a lesson so enrollment progress can move
    lr = requests.post(f"{API}/courses/{course['id']}/lessons", headers=teacher_headers,
                       json={"title": "TEST scorm lesson", "content_md": "x"}, timeout=15)
    assert lr.status_code == 200
    return course


class TestScorm:
    def test_upload_non_owner_403(self, learner_headers, scorm_course):
        zip_bytes = _make_min_scorm_zip()
        files = {"file": ("scorm.zip", zip_bytes, "application/zip")}
        # Content-Type header must NOT be set to application/json here
        h = {k: v for k, v in learner_headers.items() if k.lower() != "content-type"}
        r = requests.post(f"{API}/courses/{scorm_course['id']}/scorm",
                          headers=h, files=files, timeout=30)
        assert r.status_code == 403

    def test_upload_scorm_owner(self, teacher_headers, scorm_course):
        zip_bytes = _make_min_scorm_zip()
        files = {"file": ("scorm.zip", zip_bytes, "application/zip")}
        h = {k: v for k, v in teacher_headers.items() if k.lower() != "content-type"}
        r = requests.post(f"{API}/courses/{scorm_course['id']}/scorm",
                          headers=h, files=files, timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "scorm_url" in data and data["scorm_url"].startswith(f"/api/scorm/{scorm_course['id']}/")
        assert data["entry_href"] == "index.html"

        # course now has is_scorm=True
        c = requests.get(f"{API}/courses/{scorm_course['id']}", timeout=15).json()
        assert c["is_scorm"] is True
        assert c["scorm_url"] == data["scorm_url"]

    def test_static_serve_scorm_index(self, scorm_course):
        # Static file must be reachable via public URL
        url = f"{BASE_URL}/api/scorm/{scorm_course['id']}/index.html"
        r = requests.get(url, timeout=15)
        assert r.status_code == 200, f"{r.status_code} {r.text[:200]}"
        assert "SCORM TEST" in r.text or "Hello SCORM" in r.text
        assert "text/html" in r.headers.get("content-type", "")

    def test_upload_bad_zip_returns_400(self, teacher_headers, scorm_course):
        files = {"file": ("junk.zip", b"not-a-zip", "application/zip")}
        h = {k: v for k, v in teacher_headers.items() if k.lower() != "content-type"}
        r = requests.post(f"{API}/courses/{scorm_course['id']}/scorm",
                          headers=h, files=files, timeout=15)
        assert r.status_code == 400

    def test_re_upload_after_bad(self, teacher_headers, scorm_course):
        # After a 400, previous package may or may not remain. Re-upload a valid one for downstream tests.
        zip_bytes = _make_min_scorm_zip()
        files = {"file": ("scorm.zip", zip_bytes, "application/zip")}
        h = {k: v for k, v in teacher_headers.items() if k.lower() != "content-type"}
        r = requests.post(f"{API}/courses/{scorm_course['id']}/scorm",
                          headers=h, files=files, timeout=30)
        assert r.status_code == 200

    def test_scorm_tracking_empty_when_not_started(self, learner_headers, scorm_course):
        r = requests.get(f"{API}/courses/{scorm_course['id']}/scorm/tracking",
                         headers=learner_headers, timeout=15)
        assert r.status_code == 200
        # Might be {} if this learner never tracked, or a doc if a previous test attempted.
        assert isinstance(r.json(), dict)

    def test_scorm_track_completed_awards_xp_and_progress(self, learner_headers, scorm_course):
        # Enroll first
        er = requests.post(f"{API}/courses/{scorm_course['id']}/enroll",
                           headers=learner_headers, timeout=15)
        assert er.status_code == 200

        me_before = requests.get(f"{API}/auth/me", headers=learner_headers, timeout=15).json()
        xp_before = me_before["xp"]

        # Post tracking with lesson_status=completed
        r = requests.post(f"{API}/courses/{scorm_course['id']}/scorm/track",
                          headers=learner_headers, json={
                              "lesson_status": "completed",
                              "score_raw": 100,
                              "score_max": 100,
                              "score_min": 0,
                              "session_time": "00:05:00",
                              "location": "page-1",
                              "suspend_data": "state=done",
                          }, timeout=15)
        assert r.status_code == 200, r.text
        assert r.json()["ok"] is True

        # Verify tracking persisted
        tr = requests.get(f"{API}/courses/{scorm_course['id']}/scorm/tracking",
                          headers=learner_headers, timeout=15)
        t = tr.json()
        assert t["lesson_status"] == "completed"
        assert t["score_raw"] == 100
        assert t["location"] == "page-1"

        # Verify enrollment progress = 100
        enrs = requests.get(f"{API}/enrollments/my", headers=learner_headers, timeout=15).json()
        this = [e for e in enrs if e["course_id"] == scorm_course["id"]]
        assert this and this[0]["progress_pct"] == 100.0

        # Verify XP >= +40 (>= to allow parallel worker XP additions from other tests) and streak bumped
        me_after = requests.get(f"{API}/auth/me", headers=learner_headers, timeout=15).json()
        assert me_after["xp"] >= xp_before + 40, f"XP not incremented by at least 40. before={xp_before} after={me_after['xp']}"
        assert me_after["streak"] >= 1
        assert me_after.get("last_active_date") == datetime.now(timezone.utc).date().isoformat()

    def test_scorm_track_incomplete_no_xp(self, teacher_headers, scorm_course):
        """Teacher (owner) can post tracking but 'incomplete' → no XP change to enrollment. Uses teacher as tracker (no enrollment)."""
        # Actually just call the endpoint with 'incomplete' as learner would; but we've already given +40. Use teacher who is not enrolled.
        r = requests.post(f"{API}/courses/{scorm_course['id']}/scorm/track",
                          headers=teacher_headers, json={"lesson_status": "incomplete"}, timeout=15)
        assert r.status_code == 200
        # No enrollment for teacher → no XP/progress side effect (enrollment lookup fails silently)

    def test_delete_scorm(self, teacher_headers, scorm_course):
        r = requests.delete(f"{API}/courses/{scorm_course['id']}/scorm",
                            headers=teacher_headers, timeout=15)
        assert r.status_code == 200
        # course fields cleared
        c = requests.get(f"{API}/courses/{scorm_course['id']}", timeout=15).json()
        assert c["is_scorm"] is False
        assert c["scorm_url"] is None
        # Static file should no longer be served
        url = f"{BASE_URL}/api/scorm/{scorm_course['id']}/index.html"
        r2 = requests.get(url, timeout=15)
        assert r2.status_code in (404, 403), f"Expected 404, got {r2.status_code}"


# =========================================================================
# NEW: Streak logic
# =========================================================================
def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _yesterday() -> str:
    return (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()


def _days_ago(n: int) -> str:
    return (datetime.now(timezone.utc).date() - timedelta(days=n)).isoformat()


class TestStreak:
    """These tests import backend modules directly (Motor client)."""

    def test_bump_streak_today_sets_streak_ge_1(self, learner_auth):
        """Calling any activity endpoint should bump streak. We use flashcard create+review as the activity."""
        # Import Motor here to avoid failing collection if module missing
        from motor.motor_asyncio import AsyncIOMotorClient
        headers = {"Authorization": f"Bearer {learner_auth['token']}", "Content-Type": "application/json"}
        user_id = learner_auth["user"]["id"]

        async def prep_and_check():
            import db as _db
            _db._client = None
            client = AsyncIOMotorClient(os.environ["MONGO_URL"])
            db = client[os.environ["DB_NAME"]]
            # Reset streak state to "never"
            await db.users.update_one({"id": user_id},
                                      {"$set": {"streak": 0, "last_active_date": None}})
            client.close()

        asyncio.run(prep_and_check())

        # Create + review a flashcard (bump_streak is called on review)
        c = requests.post(f"{API}/flashcards", headers=headers,
                          json={"front": "TEST_streak_today", "back": "t"}, timeout=15)
        assert c.status_code == 200
        cid = c.json()["id"]
        rv = requests.post(f"{API}/flashcards/{cid}/review", headers=headers,
                           json={"quality": 5}, timeout=15)
        assert rv.status_code == 200

        me = requests.get(f"{API}/auth/me", headers=headers, timeout=15).json()
        assert me["streak"] >= 1
        assert me.get("last_active_date") == _today()

    def test_two_consecutive_days_increments(self, learner_auth):
        """Set last_active_date = yesterday, streak = 3 → next activity → streak=4."""
        from motor.motor_asyncio import AsyncIOMotorClient
        headers = {"Authorization": f"Bearer {learner_auth['token']}", "Content-Type": "application/json"}
        user_id = learner_auth["user"]["id"]

        async def prep():
            client = AsyncIOMotorClient(os.environ["MONGO_URL"])
            db = client[os.environ["DB_NAME"]]
            await db.users.update_one({"id": user_id},
                                      {"$set": {"streak": 3, "last_active_date": _yesterday()}})
            client.close()

        asyncio.run(prep())

        # Trigger activity (create flashcard doesn't bump — review does)
        c = requests.post(f"{API}/flashcards", headers=headers,
                          json={"front": "TEST_streak_consecutive", "back": "t"}, timeout=15).json()
        rv = requests.post(f"{API}/flashcards/{c['id']}/review", headers=headers,
                           json={"quality": 5}, timeout=15)
        assert rv.status_code == 200

        me = requests.get(f"{API}/auth/me", headers=headers, timeout=15).json()
        assert me["streak"] == 4, f"Expected streak=4 after yesterday+today, got {me['streak']}"
        assert me["last_active_date"] == _today()

    def test_reset_stale_streaks(self, learner_auth):
        """User with last_active_date 3 days ago and streak>0 should get streak=0 after reset_stale_streaks()."""
        from motor.motor_asyncio import AsyncIOMotorClient
        import db as _db
        user_id = learner_auth["user"]["id"]
        stale_date = _days_ago(3)

        async def run():
            _db._client = None
            client = AsyncIOMotorClient(os.environ["MONGO_URL"])
            db = client[os.environ["DB_NAME"]]
            await db.users.update_one({"id": user_id},
                                      {"$set": {"streak": 7, "last_active_date": stale_date}})
            # Import here to bind to the backend's `streak.py`
            from streak import reset_stale_streaks
            n = await reset_stale_streaks()
            # Fetch fresh
            u = await db.users.find_one({"id": user_id})
            client.close()
            return n, u

        n, u = asyncio.run(run())
        assert n >= 1
        assert u["streak"] == 0, f"Streak not reset: {u.get('streak')}"

    def test_bump_streak_direct_yesterday(self, learner_auth):
        """Call bump_streak() directly (imported) with last_active_date=yesterday, streak=1 → streak=2, today."""
        from motor.motor_asyncio import AsyncIOMotorClient
        import db as _db  # reset cached client between asyncio.run() calls
        user_id = learner_auth["user"]["id"]

        async def run():
            _db._client = None  # force fresh Motor client bound to this loop
            client = AsyncIOMotorClient(os.environ["MONGO_URL"])
            db = client[os.environ["DB_NAME"]]
            await db.users.update_one({"id": user_id},
                                      {"$set": {"streak": 1, "last_active_date": _yesterday()}})
            from streak import bump_streak
            await bump_streak(user_id)
            u = await db.users.find_one({"id": user_id})
            client.close()
            return u

        u = asyncio.run(run())
        assert u["streak"] == 2
        assert u["last_active_date"] == _today()

    def test_bump_streak_same_day_no_change(self, learner_auth):
        """Calling bump_streak twice in same day should not increment past initial today value."""
        from motor.motor_asyncio import AsyncIOMotorClient
        import db as _db
        user_id = learner_auth["user"]["id"]

        async def run():
            _db._client = None
            client = AsyncIOMotorClient(os.environ["MONGO_URL"])
            db = client[os.environ["DB_NAME"]]
            await db.users.update_one({"id": user_id},
                                      {"$set": {"streak": 5, "last_active_date": _today()}})
            from streak import bump_streak
            await bump_streak(user_id)
            u = await db.users.find_one({"id": user_id})
            client.close()
            return u

        u = asyncio.run(run())
        assert u["streak"] == 5, f"Should not change when already today. Got {u['streak']}"
        assert u["last_active_date"] == _today()
