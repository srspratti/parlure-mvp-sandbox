from pathlib import Path
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """App configuration. Every value can be overridden via environment
    variables or a .env file (see .env.example)."""

    app_name: str = "Parlure"
    environment: str = "dev"                      # dev | prod
    secret_key: str = "dev-only-secret-change-me-in-prod-32b!"         # JWT signing key
    token_ttl_hours: int = 24 * 14

    # --- PILOT SWITCH -------------------------------------------------
    # "sandbox": beta testing with a teacher + a few test accounts. Payments
    #            and subscription tiers are OUT of scope, so voice-thread
    #            quotas are effectively unlimited and everyone behaves like
    #            "gold". Set to "off" to restore the full tier/quota behaviour
    #            for the real Parlure launch. This is the ONLY line you flip
    #            to move between "pilot" and "full product" quota behaviour.
    pilot_mode: str = "sandbox"                   # sandbox | off

    # sqlite by default; point to Postgres in prod, e.g.
    # postgresql+psycopg://user:pass@host:5432/parlure
    database_url: str = f"sqlite:///{BASE_DIR / 'data' / 'parlure.db'}"

    # Local disk in dev. Swap to the S3 adapter in prod
    # (see services/storage.py for the seam).
    media_dir: Path = BASE_DIR / "data" / "media"

    # AI: leave blank to run in mock mode (fully demoable offline).
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-6"

    # Monthly voice-thread quota per subscription tier (F3.3 / F10).
    voice_quota_basic: int = 0
    voice_quota_premium: int = 4
    voice_quota_gold: int = 12

    # Q&A dedup: minimum similarity (0..1) to surface an existing answer.
    qa_similarity_threshold: float = 0.12

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
settings.media_dir.mkdir(parents=True, exist_ok=True)

# In the sandbox pilot, quotas are lifted entirely (a very large number stands
# in for "unlimited") so testers never hit a 402 paywall while we validate the
# teaching workflows. Flip pilot_mode to "off" and these revert to the real
# per-tier limits above for the full launch.
_UNLIMITED = 10**9
if settings.pilot_mode == "sandbox":
    TIER_VOICE_QUOTA = {"basic": _UNLIMITED, "premium": _UNLIMITED, "gold": _UNLIMITED}
else:
    TIER_VOICE_QUOTA = {
        "basic": settings.voice_quota_basic,
        "premium": settings.voice_quota_premium,
        "gold": settings.voice_quota_gold,
    }
