"""Shared fixtures for backend API tests."""
import os
import time
import requests
import pytest

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") if os.environ.get("REACT_APP_BACKEND_URL") else "https://polyglot-hub-230.preview.emergentagent.com"

LEARNER = {"email": "test.learner@bonjour.dev", "password": "password123", "name": "Marie Dubois"}
TEACHER = {"email": "prof.pierre@bonjour.dev", "password": "password123", "name": "Pierre Lefevre"}


@pytest.fixture(scope="session")
def base_url():
    return BASE_URL


@pytest.fixture(scope="session")
def http():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


def _login_or_register(session, email, password, name, role, dialect):
    r = session.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": password}, timeout=15)
    if r.status_code == 200:
        return r.json()
    r = session.post(
        f"{BASE_URL}/api/auth/register",
        json={"email": email, "password": password, "name": name, "role": role, "dialect_preference": dialect},
        timeout=15,
    )
    assert r.status_code == 200, f"Register failed: {r.status_code} {r.text}"
    return r.json()


@pytest.fixture(scope="session")
def learner_auth(http):
    data = _login_or_register(http, LEARNER["email"], LEARNER["password"], LEARNER["name"], "learner", "quebec")
    return data  # {token, user}


@pytest.fixture(scope="session")
def teacher_auth(http):
    data = _login_or_register(http, TEACHER["email"], TEACHER["password"], TEACHER["name"], "teacher", "european")
    return data


@pytest.fixture(scope="session")
def learner_headers(learner_auth):
    return {"Authorization": f"Bearer {learner_auth['token']}", "Content-Type": "application/json"}


@pytest.fixture(scope="session")
def teacher_headers(teacher_auth):
    return {"Authorization": f"Bearer {teacher_auth['token']}", "Content-Type": "application/json"}


@pytest.fixture(scope="session")
def unique_email():
    return f"TEST_user_{int(time.time()*1000)}@bonjour.dev"


@pytest.fixture(scope="session")
def shared_course(teacher_headers):
    """Create a lightweight manual course once per session for cross-class tests."""
    import uuid as _uuid
    title = f"TEST Shared Course {_uuid.uuid4().hex[:6]}"
    payload = {
        "title": title,
        "description": "shared test course",
        "dialect": "both",
        "level": "A1",
        "topics": ["shared"],
        "tags": ["test"],
    }
    r = requests.post(f"{BASE_URL}/api/courses", headers=teacher_headers, json=payload, timeout=15)
    assert r.status_code == 200, r.text
    course = r.json()
    # Add a manual lesson by creating another course path: we need at least one lesson id for complete-lesson tests
    # Since Course model auto-generates empty lessons list, we cannot mark a lesson complete without a real lesson.
    # Workaround: enroll and mark lesson complete using a fabricated id — completion will still update progress
    # but the test that follows uses AI-generated course lessons instead. This fixture is used only for enrollment.
    return course
