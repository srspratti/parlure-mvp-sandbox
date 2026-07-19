"""Iteration 3: SCORM 2004 tests + size / mime validation.

- SCORM 2004 detection via imsmanifest.xml schemaversion / adlseq / adlnav
- SCORM 2004 tracking with completion_status='completed' → progress=100 + XP
- SCORM 2004 tracking with success_status='passed' → progress=100 + XP
- Upload rejection for wrong mime type (text/plain)
- Upload rejection for oversized zip (>50 MB)  [may skip when zip build too slow]
"""
import io
import os
import sys
import uuid
import zipfile
import asyncio
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
API = f"{BASE_URL}/api"


def _make_scorm_2004_zip() -> bytes:
    """Minimal SCORM 2004 (4th edition) package with adlseq/adlnav namespaces + schemaversion 2004."""
    manifest = """<?xml version="1.0" encoding="UTF-8"?>
<manifest identifier="TEST_MANIFEST_2004" version="2004"
  xmlns="http://www.imsglobal.org/xsd/imscp_v1p1"
  xmlns:adlcp="http://www.adlnet.org/xsd/adlcp_v1p3"
  xmlns:adlseq="http://www.adlnet.org/xsd/adlseq_v1p3"
  xmlns:adlnav="http://www.adlnet.org/xsd/adlnav_v1p3">
  <metadata>
    <schema>ADL SCORM</schema>
    <schemaversion>2004 4th Edition</schemaversion>
  </metadata>
  <organizations default="ORG-1">
    <organization identifier="ORG-1">
      <title>TEST SCORM 2004</title>
      <item identifier="ITEM-1" identifierref="RES-1">
        <title>Launch</title>
      </item>
    </organization>
  </organizations>
  <resources>
    <resource identifier="RES-1" type="webcontent" adlcp:scormType="sco" href="index.html">
      <file href="index.html"/>
    </resource>
  </resources>
</manifest>
"""
    index = "<!doctype html><html><body><h1>SCORM 2004 TEST</h1></body></html>"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("imsmanifest.xml", manifest)
        zf.writestr("index.html", index)
    return buf.getvalue()


def _make_scorm_12_zip() -> bytes:
    manifest = """<?xml version="1.0" encoding="UTF-8"?>
<manifest identifier="TEST_MANIFEST_12" version="1.2"
  xmlns="http://www.imsproject.org/xsd/imscp_rootv1p1p2"
  xmlns:adlcp="http://www.adlnet.org/xsd/adlcp_rootv1p2">
  <metadata>
    <schema>ADL SCORM</schema>
    <schemaversion>1.2</schemaversion>
  </metadata>
  <organizations default="ORG-1">
    <organization identifier="ORG-1">
      <item identifier="ITEM-1" identifierref="RES-1"><title>x</title></item>
    </organization>
  </organizations>
  <resources>
    <resource identifier="RES-1" type="webcontent" adlcp:scormtype="sco" href="index.html">
      <file href="index.html"/>
    </resource>
  </resources>
</manifest>
"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("imsmanifest.xml", manifest)
        zf.writestr("index.html", "<!doctype html><html><body>1.2</body></html>")
    return buf.getvalue()


@pytest.fixture(scope="module")
def scorm_2004_course(teacher_headers):
    title = f"TEST SCORM 2004 Course {uuid.uuid4().hex[:6]}"
    r = requests.post(f"{API}/courses", headers=teacher_headers, json={
        "title": title, "description": "scorm2004", "dialect": "both", "level": "A1",
    }, timeout=15)
    assert r.status_code == 200
    course = r.json()
    # add one lesson so enrollments make sense
    requests.post(f"{API}/courses/{course['id']}/lessons", headers=teacher_headers,
                  json={"title": "TEST scorm2004 lesson"}, timeout=15)
    return course


class TestScormValidation:
    def test_rejects_wrong_mime_type(self, teacher_headers, scorm_2004_course):
        # Send valid zip bytes but with a bogus text/plain content type
        h = {k: v for k, v in teacher_headers.items() if k.lower() != "content-type"}
        files = {"file": ("scorm.zip", _make_scorm_12_zip(), "text/plain")}
        r = requests.post(f"{API}/courses/{scorm_2004_course['id']}/scorm",
                          headers=h, files=files, timeout=30)
        assert r.status_code == 400, f"Expected 400 for text/plain mime, got {r.status_code} {r.text[:200]}"
        assert "type" in r.json().get("detail", "").lower() or "zip" in r.json().get("detail", "").lower()

    def test_accepts_application_zip(self, teacher_headers, scorm_2004_course):
        h = {k: v for k, v in teacher_headers.items() if k.lower() != "content-type"}
        files = {"file": ("scorm.zip", _make_scorm_12_zip(), "application/zip")}
        r = requests.post(f"{API}/courses/{scorm_2004_course['id']}/scorm",
                          headers=h, files=files, timeout=30)
        assert r.status_code == 200, r.text

    def test_accepts_application_x_zip_compressed(self, teacher_headers, scorm_2004_course):
        h = {k: v for k, v in teacher_headers.items() if k.lower() != "content-type"}
        files = {"file": ("scorm.zip", _make_scorm_12_zip(), "application/x-zip-compressed")}
        r = requests.post(f"{API}/courses/{scorm_2004_course['id']}/scorm",
                          headers=h, files=files, timeout=30)
        assert r.status_code == 200, r.text

    def test_accepts_octet_stream(self, teacher_headers, scorm_2004_course):
        h = {k: v for k, v in teacher_headers.items() if k.lower() != "content-type"}
        files = {"file": ("scorm.zip", _make_scorm_12_zip(), "application/octet-stream")}
        r = requests.post(f"{API}/courses/{scorm_2004_course['id']}/scorm",
                          headers=h, files=files, timeout=30)
        assert r.status_code == 200, r.text

    def test_rejects_oversized_zip(self, teacher_headers, scorm_2004_course):
        """Build a zip > 50 MB by stuffing incompressible random data."""
        # 51 MB of random-ish data (won't compress much)
        big = os.urandom(51 * 1024 * 1024)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:  # stored (no compression) so payload stays big
            zf.writestr("imsmanifest.xml", "<manifest/>")
            zf.writestr("big.bin", big)
        zip_bytes = buf.getvalue()
        assert len(zip_bytes) > 50 * 1024 * 1024, f"Test zip only {len(zip_bytes)} bytes"

        h = {k: v for k, v in teacher_headers.items() if k.lower() != "content-type"}
        files = {"file": ("big.zip", zip_bytes, "application/zip")}
        r = requests.post(f"{API}/courses/{scorm_2004_course['id']}/scorm",
                          headers=h, files=files, timeout=120)
        assert r.status_code == 400, f"Expected 400 for >50MB zip, got {r.status_code} {r.text[:200]}"
        assert "large" in r.json().get("detail", "").lower() or "50" in r.json().get("detail", "")


class TestScorm2004Detection:
    def test_upload_2004_package_sets_version(self, teacher_headers, scorm_2004_course):
        h = {k: v for k, v in teacher_headers.items() if k.lower() != "content-type"}
        files = {"file": ("scorm2004.zip", _make_scorm_2004_zip(), "application/zip")}
        r = requests.post(f"{API}/courses/{scorm_2004_course['id']}/scorm",
                          headers=h, files=files, timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data.get("scorm_version") == "2004", f"Expected version=2004, got {data.get('scorm_version')}"

        # Course document updated
        c = requests.get(f"{API}/courses/{scorm_2004_course['id']}", timeout=15).json()
        assert c.get("scorm_version") == "2004"
        assert c["is_scorm"] is True

    def test_upload_12_package_defaults_to_12(self, teacher_headers):
        # Fresh course
        r = requests.post(f"{API}/courses", headers=teacher_headers, json={
            "title": f"TEST SCORM 1.2 v-detect {uuid.uuid4().hex[:6]}",
            "description": "12", "dialect": "both", "level": "A1",
        }, timeout=15)
        cid = r.json()["id"]
        h = {k: v for k, v in teacher_headers.items() if k.lower() != "content-type"}
        files = {"file": ("scorm.zip", _make_scorm_12_zip(), "application/zip")}
        up = requests.post(f"{API}/courses/{cid}/scorm", headers=h, files=files, timeout=30)
        assert up.status_code == 200, up.text
        assert up.json().get("scorm_version") == "1.2"

        c = requests.get(f"{API}/courses/{cid}", timeout=15).json()
        assert c.get("scorm_version") == "1.2"


class TestScorm2004Tracking:
    def test_completion_status_completed_awards_xp_and_progress(self, teacher_headers, learner_headers, scorm_2004_course):
        cid = scorm_2004_course["id"]

        # Ensure a SCORM 2004 upload is present
        h = {k: v for k, v in teacher_headers.items() if k.lower() != "content-type"}
        files = {"file": ("scorm2004.zip", _make_scorm_2004_zip(), "application/zip")}
        requests.post(f"{API}/courses/{cid}/scorm", headers=h, files=files, timeout=30)

        # Enroll learner
        er = requests.post(f"{API}/courses/{cid}/enroll", headers=learner_headers, timeout=15)
        assert er.status_code == 200

        me_before = requests.get(f"{API}/auth/me", headers=learner_headers, timeout=15).json()
        xp_before = me_before["xp"]

        r = requests.post(f"{API}/courses/{cid}/scorm/track",
                          headers=learner_headers, json={
                              "completion_status": "completed",
                              "success_status": "unknown",
                              "score_scaled": 0.85,
                          }, timeout=15)
        assert r.status_code == 200, r.text
        assert r.json()["ok"] is True

        # tracking persisted
        tr = requests.get(f"{API}/courses/{cid}/scorm/tracking",
                          headers=learner_headers, timeout=15).json()
        assert tr.get("completion_status") == "completed"
        assert tr.get("score_scaled") == 0.85

        # progress
        enrs = requests.get(f"{API}/enrollments/my", headers=learner_headers, timeout=15).json()
        this = [e for e in enrs if e["course_id"] == cid]
        assert this and this[0]["progress_pct"] == 100.0

        me_after = requests.get(f"{API}/auth/me", headers=learner_headers, timeout=15).json()
        assert me_after["xp"] >= xp_before + 40, f"XP not awarded: before={xp_before} after={me_after['xp']}"

    def test_success_status_passed_marks_100(self, teacher_headers, learner_headers):
        """Fresh course to isolate — success_status=passed alone should trigger completion."""
        r = requests.post(f"{API}/courses", headers=teacher_headers, json={
            "title": f"TEST SCORM2004 success {uuid.uuid4().hex[:6]}",
            "description": "s", "dialect": "both", "level": "A1",
        }, timeout=15)
        cid = r.json()["id"]
        h = {k: v for k, v in teacher_headers.items() if k.lower() != "content-type"}
        files = {"file": ("s.zip", _make_scorm_2004_zip(), "application/zip")}
        requests.post(f"{API}/courses/{cid}/scorm", headers=h, files=files, timeout=30)
        requests.post(f"{API}/courses/{cid}/enroll", headers=learner_headers, timeout=15)

        r2 = requests.post(f"{API}/courses/{cid}/scorm/track",
                           headers=learner_headers, json={
                               "success_status": "passed",
                               "completion_status": "incomplete",
                           }, timeout=15)
        assert r2.status_code == 200

        enrs = requests.get(f"{API}/enrollments/my", headers=learner_headers, timeout=15).json()
        this = [e for e in enrs if e["course_id"] == cid]
        assert this and this[0]["progress_pct"] == 100.0, f"Progress not 100 on passed: {this}"

    def test_incomplete_tracking_does_not_mark_100(self, teacher_headers, learner_headers):
        r = requests.post(f"{API}/courses", headers=teacher_headers, json={
            "title": f"TEST SCORM2004 incomplete {uuid.uuid4().hex[:6]}",
            "description": "i", "dialect": "both", "level": "A1",
        }, timeout=15)
        cid = r.json()["id"]
        h = {k: v for k, v in teacher_headers.items() if k.lower() != "content-type"}
        files = {"file": ("s.zip", _make_scorm_2004_zip(), "application/zip")}
        requests.post(f"{API}/courses/{cid}/scorm", headers=h, files=files, timeout=30)
        requests.post(f"{API}/courses/{cid}/enroll", headers=learner_headers, timeout=15)

        r2 = requests.post(f"{API}/courses/{cid}/scorm/track",
                           headers=learner_headers, json={
                               "completion_status": "incomplete",
                               "success_status": "unknown",
                           }, timeout=15)
        assert r2.status_code == 200

        enrs = requests.get(f"{API}/enrollments/my", headers=learner_headers, timeout=15).json()
        this = [e for e in enrs if e["course_id"] == cid]
        assert this and this[0]["progress_pct"] < 100.0
