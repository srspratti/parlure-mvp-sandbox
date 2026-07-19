"""SCORM 1.2 package extraction + manifest parsing.

Extracts uploaded SCORM zip to disk under `SCORM_CONTENT_DIR/<course_id>/`
and parses `imsmanifest.xml` to find the launch entry point.
"""
import os
import zipfile
import shutil
import logging
from pathlib import Path
from typing import Optional
import xml.etree.ElementTree as ET

logger = logging.getLogger("bonjour.scorm")

SCORM_CONTENT_DIR = Path(__file__).parent / "scorm_content"
SCORM_CONTENT_DIR.mkdir(parents=True, exist_ok=True)

MAX_SCORM_ZIP_BYTES = 50 * 1024 * 1024  # 50 MB
ALLOWED_MIMES = {"application/zip", "application/x-zip-compressed", "application/octet-stream"}


class ScormError(Exception):
    pass


def validate_upload(content_type: str | None, size_bytes: int) -> None:
    """Guard-rails BEFORE unzipping — raise ScormError on violation."""
    if size_bytes > MAX_SCORM_ZIP_BYTES:
        raise ScormError(f"File too large ({size_bytes // (1024*1024)} MB). Max 50 MB.")
    if content_type and content_type.lower() not in ALLOWED_MIMES:
        raise ScormError(f"Unsupported file type: {content_type}. Please upload a .zip package.")


def detect_scorm_version(course_dir: Path) -> str:
    """Return '1.2' or '2004' by inspecting imsmanifest.xml for the schemaversion tag."""
    manifest = None
    for p in course_dir.rglob("imsmanifest.xml"):
        manifest = p
        break
    if not manifest:
        return "1.2"
    try:
        text = manifest.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return "1.2"
    if "2004" in text.lower() or "adlseq" in text.lower() or "adlnav" in text.lower():
        return "2004"
    return "1.2"


def _safe_extract(zf: zipfile.ZipFile, dest: Path) -> None:
    """Extract while preventing path traversal ('zip-slip')."""
    dest_resolved = dest.resolve()
    for member in zf.infolist():
        target = (dest / member.filename).resolve()
        if not str(target).startswith(str(dest_resolved)):
            raise ScormError(f"Unsafe path in zip: {member.filename}")
    zf.extractall(dest)


def _find_launch_href(manifest_path: Path) -> Optional[str]:
    """Parse imsmanifest.xml and return the launch href of the first SCO resource.

    Falls back to first resource with an href if no `adlcp:scormtype='sco'` is found.
    """
    try:
        tree = ET.parse(manifest_path)
        root = tree.getroot()
    except Exception as e:
        raise ScormError(f"Invalid imsmanifest.xml: {e}")

    # Handle default namespaces without hard-coding them
    def local(tag: str) -> str:
        return tag.split("}", 1)[-1] if "}" in tag else tag

    # Build map of resource identifier -> href, scormtype
    resources: dict[str, dict] = {}
    for elem in root.iter():
        if local(elem.tag) == "resource":
            identifier = elem.attrib.get("identifier") or ""
            href = elem.attrib.get("href")
            # scormtype may be under adlcp namespace
            scormtype = None
            for k, v in elem.attrib.items():
                if k.endswith("scormtype") or local(k) == "scormtype":
                    scormtype = v
            if href:
                resources[identifier] = {"href": href, "scormtype": (scormtype or "").lower()}

    # 1) organizations → first item's identifierref → resource href
    for org_container in root.iter():
        if local(org_container.tag) != "organizations":
            continue
        for item in org_container.iter():
            if local(item.tag) == "item":
                ref = item.attrib.get("identifierref")
                if ref and ref in resources:
                    return resources[ref]["href"]

    # 2) First SCO resource
    for r in resources.values():
        if r["scormtype"] == "sco":
            return r["href"]

    # 3) Any resource with href
    for r in resources.values():
        if r.get("href"):
            return r["href"]

    return None


def extract_scorm_package(course_id: str, upload_bytes: bytes) -> str:
    """Extract SCORM zip for a course, return the entry href (relative path inside the course dir)."""
    if not upload_bytes:
        raise ScormError("Empty upload")

    dest = SCORM_CONTENT_DIR / course_id
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)

    tmp_zip = dest / "_upload.zip"
    tmp_zip.write_bytes(upload_bytes)

    try:
        with zipfile.ZipFile(tmp_zip, "r") as zf:
            _safe_extract(zf, dest)
    except zipfile.BadZipFile:
        raise ScormError("Uploaded file is not a valid ZIP archive.")
    finally:
        try:
            tmp_zip.unlink()
        except Exception:
            pass

    # Find imsmanifest.xml
    manifest = None
    for p in dest.rglob("imsmanifest.xml"):
        manifest = p
        break

    if not manifest:
        raise ScormError("imsmanifest.xml not found in package")

    # If manifest is nested, move contents up to course root
    if manifest.parent != dest:
        for child in list(manifest.parent.iterdir()):
            target = dest / child.name
            if target.exists():
                if target.is_dir():
                    shutil.rmtree(target)
                else:
                    target.unlink()
            shutil.move(str(child), str(target))
        try:
            manifest.parent.rmdir()
        except Exception:
            pass
        manifest = dest / "imsmanifest.xml"

    href = _find_launch_href(manifest)
    if not href:
        raise ScormError("No launchable resource found in manifest")

    # Normalise slashes and strip any leading ./
    href = href.replace("\\", "/").lstrip("./")
    return href


def remove_scorm_package(course_id: str) -> None:
    dest = SCORM_CONTENT_DIR / course_id
    if dest.exists():
        shutil.rmtree(dest)
