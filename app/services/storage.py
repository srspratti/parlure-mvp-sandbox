"""Media storage seam. Local disk in dev; implement S3Storage for prod by
satisfying the same two methods (put/url) and switching in config."""
import re
import time
from pathlib import Path

from ..config import settings


class LocalStorage:
    def put(self, data: bytes, suggested_name: str, subdir: str = "voice") -> str:
        safe = re.sub(r"[^A-Za-z0-9_.-]", "_", suggested_name)[-80:]
        rel = f"{subdir}/{int(time.time()*1000)}_{safe}"
        path = settings.media_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return rel

    def path(self, rel: str) -> Path:
        p = (settings.media_dir / rel).resolve()
        if settings.media_dir.resolve() not in p.parents:
            raise ValueError("invalid media path")
        return p


storage = LocalStorage()
