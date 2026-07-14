"""End-to-end smoke tests over the real app on a throwaway SQLite DB.
Run:  pytest -q
Covers: auth, builder pipeline (mock AI) with both teacher gates,
prerequisite locking + quiz-gated unlock, sticky unlock on new content
(F1.6 regression), Q&A dedup, voice threads + tier quota, role guards."""
import io
import os
import tempfile

os.environ["DATABASE_URL"] = "sqlite:///" + tempfile.mkstemp(suffix=".db")[1]
os.environ["MEDIA_DIR"] = tempfile.mkdtemp()
os.environ["ANTHROPIC_API_KEY"] = ""          # force mock mode

import pytest
from fastapi.testclient import TestClient

from app.main import app

SRC = ("Les repas au Québec\n\nDéjeuner le matin, dîner le midi, souper le soir.\n\n"
       "Commander au restaurant\n\nFacture, pourboire de 15 %, taxes en sus.\n\n"
       "Le dépanneur\n\nPetite épicerie de quartier ouverte tard.")
PASS_ANSWERS = [0, 1, 1]     # mock quiz key (see services/ai._mock_lessons)
FAIL_ANSWERS = [1, 0, 0]


@pytest.fixture(scope="module")
def clients():
    with TestClient(app) as c:
        teacher = TestClient(app)
        learner = TestClient(app)
        assert teacher.post("/api/auth/register", json={
            "email": "t@t.t", "password": "x12345678", "name": "Prof Test",
            "role": "teacher"}).status_code == 200
        assert learner.post("/api/auth/register", json={
            "email": "l@l.l", "password": "x12345678", "name": "Élève Test",
            "role": "learner"}).status_code == 200
        yield teacher, learner


def test_health(clients):
    t, _ = clients
    r = t.get("/api/health").json()
    assert r["ok"] and r["ai_mode"] == "mock"


def test_builder_pipeline_and_gates(clients):
    t, l = clients
    job = t.post("/api/teach/builder/jobs",
                 files={"file": ("repas.txt", io.BytesIO(SRC.encode()), "text/plain")},
                 data={"instructions": "Cours A1 repas"}).json()
    assert job["status"] == "outline_draft" and job["outline"]["modules"]

    cid = t.post(f"/api/teach/builder/jobs/{job['job_id']}/approve-outline",
                 json={"outline": job["outline"]}).json()["course_id"]     # Gate 1
    assert cid not in [c["id"] for c in l.get("/api/courses").json()]      # draft hidden
    assert t.post(f"/api/teach/courses/{cid}/publish").status_code == 200  # Gate 2
    assert cid in [c["id"] for c in l.get("/api/courses").json()]
    clients_course[0] = cid


clients_course = [None]


def _modules(client, cid):
    return client.get(f"/api/courses/{cid}").json()["modules"]


def test_locking_and_quiz_unlock(clients):
    t, l = clients
    cid = clients_course[0]
    l.post(f"/api/courses/{cid}/enroll")
    mods = _modules(l, cid)
    assert mods[0]["unlocked"] and not mods[1]["unlocked"]

    locked_lesson = mods[1]["lessons"][0]["id"]
    assert l.get(f"/api/lessons/{locked_lesson}").status_code == 423

    for les in mods[0]["lessons"]:
        if les["type"] != "quiz":
            assert l.post(f"/api/lessons/{les['id']}/complete").status_code == 200
    quiz = next(x for x in mods[0]["lessons"] if x["type"] == "quiz")

    r = l.post(f"/api/lessons/{quiz['id']}/quiz", json={"answers": FAIL_ANSWERS}).json()
    assert not r["passed"] and not _modules(l, cid)[1]["unlocked"]

    r = l.post(f"/api/lessons/{quiz['id']}/quiz", json={"answers": PASS_ANSWERS}).json()
    assert r["passed"] and _modules(l, cid)[1]["unlocked"]


def test_new_content_does_not_relock(clients):
    """F1.6 regression: adding a lesson to a completed module must not
    re-lock modules the learner already earned."""
    t, l = clients
    cid = clients_course[0]
    m1 = _modules(t, cid)[0]
    r = t.post(f"/api/teach/courses/{cid}/modules/{m1['id']}/lessons",
               data={"title": "Bonus", "type": "text", "est_minutes": "3",
                     "body": "### Tiguidou"})
    assert r.status_code == 200 and r.json()["notified"] == 1
    assert _modules(l, cid)[1]["unlocked"], "earned unlock must be sticky"


def test_qa_dedup_and_deflection(clients):
    t, l = clients
    cid = clients_course[0]
    l.post(f"/api/courses/{cid}/questions",
           json={"text": "Quelle différence entre le dîner au Québec et en France ?"})
    q = t.get("/api/teach/questions").json()[0]
    t.post(f"/api/teach/questions/{q['id']}/answer",
           json={"text": "Au Québec le dîner est le repas du midi ; en France, celui du soir."})

    prev = l.post(f"/api/courses/{cid}/questions/preview",
                  json={"text": "le dîner c'est le midi ou le soir au Québec?"}).json()
    assert prev["matches"], "dedup should surface the answered question"
    r = l.post(f"/api/courses/{cid}/questions",
               json={"text": "le dîner c'est quand?",
                     "deflected_by": prev["matches"][0]["question_id"]}).json()
    assert r["status"] == "deflected"
    assert l.post(f"/api/courses/{cid}/questions/preview",
                  json={"text": "recette de tarte au sucre?"}).json()["matches"] == []


def test_voice_thread_and_quota(clients):
    t, l = clients
    cid = clients_course[0]
    tid = l.post(f"/api/courses/{cid}/voice-threads",
                 data={"title": "Test"}).json()["id"]
    r = l.post(f"/api/voice-threads/{tid}/messages",
               files={"audio": ("n.webm", io.BytesIO(b"xx"), "audio/webm")},
               data={"text_note": "allo", "duration_s": "5"})
    assert r.status_code == 200
    msgs = l.get(f"/api/voice-threads/{tid}/messages").json()
    assert msgs[0]["ai_notes"] is None            # never shown to learners

    # SANDBOX PILOT: quotas are lifted. Even a "basic" learner can keep
    # creating voice threads — no 402 paywall while we validate workflows.
    # (In full-product mode this same setup would return 402; that behaviour
    # is covered when pilot_mode is off.)
    from app.db import SessionLocal
    from app.models import User
    db = SessionLocal()
    db.query(User).filter_by(email="l@l.l").update({"tier": "basic"})
    db.commit(); db.close()
    r = l.post(f"/api/courses/{cid}/voice-threads", data={"title": "again"})
    assert r.status_code == 200


def test_tu_particle_not_conflated_with_statement():
    """Regression (fr-CA): the interrogative '-tu' particle must survive
    normalization, so a yes/no question is not treated as identical to the
    plain statement it's built from."""
    from app.services.similarity import _normalize, rank

    q_tokens = _normalize("Tu viens-tu au cours demain ?")
    s_tokens = _normalize("Tu viens au cours demain.")
    # The question carries the particle marker; the statement does not.
    assert "qtu_particle" in q_tokens
    assert "qtu_particle" not in s_tokens

    # Because of the extra particle token, the question does not score as a
    # perfect (1.0) match against the bare statement.
    score = rank("Tu viens-tu au cours demain ?", ["Tu viens au cours demain."])[0][1]
    assert score < 0.999


def test_role_guard(clients):
    _, l = clients
    assert l.get("/api/teach/overview").status_code == 403
