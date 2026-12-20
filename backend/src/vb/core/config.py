"""Settings, read from environment variables prefixed VB_ (or a .env file). Invalid values fail at startup."""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Reads backend/.env, then the repo-root .env (when run from backend/); real environment variables win.
    model_config = SettingsConfigDict(env_prefix="VB_", env_file=("../.env", ".env"), extra="ignore")

    environment: str = "dev"  # dev | test | prod
    # Which database to use (portability rule P1). Default: the Docker database from compose.yaml.
    database_url: str = "postgresql+psycopg://vb:vb@localhost:5434/vb"

    # Language model. "fake": recorded replies, free (tests, CI). "claude_cli": the local claude CLI on your
    # Claude Code login (development only, no key). "anthropic": the real API (production, needs a key).
    llm_provider: Literal["fake", "claude_cli", "anthropic"] = "fake"
    anthropic_api_key: SecretStr | None = None  # VB_ANTHROPIC_API_KEY; SecretStr keeps it out of logs
    llm_default_model: str = "claude-haiku-4-5"
    llm_prompt_models: dict[str, str] = {}  # per prompt, e.g. {"tutor": "claude-sonnet-5"}
    llm_prompt_versions: dict[str, int] = {}  # pin a prompt's version, e.g. {"planner": 1}; default: the newest file

    # Capture (F3): who turns tab audio into text. "fake" (tests, CI) or "faster_whisper" (local, needs
    # `uv sync --extra capture`). Audio waits in capture_dir (default: a temp folder) only until it is transcribed.
    transcriber: Literal["fake", "faster_whisper"] = "fake"
    whisper_model: str = "small"
    capture_dir: str | None = None
    # Screenshots (F21) are kept until the learner deletes them, so never in a temp folder.
    # Default: repo/data/screenshots (git-ignored).
    screenshot_dir: str | None = None
    # Course quizzes (F25): asking the learner how they did, and counting it in the Brain, stays OFF until quiz
    # detection has been measured on at least 50 hand-labelled screenshots (GET /v1/quality/screen-labels).
    course_quiz_attempts: bool = False
    # Course fit (F28): asking "does this lecture belong here?" stays OFF until the judge's false alarms are
    # measured on at least 20 hand-labelled lectures (GET /v1/quality/course-fit). Judging still runs, to measure.
    course_fit_questions: bool = False
    course_quiz_weight: float = 1.0  # how much one platform answer counts, 0-1 (1: like one of our own)

    # Who is asking. "dev": every request is one fixed local learner (development only; refused when
    # environment is prod). "cognito": real login (stage 3).
    auth_mode: Literal["dev", "cognito"] = "dev"
    dev_learner_email: str = "dev@localhost"

    # Web pages allowed to call this API from a browser (CORS). Default: the local web dev server only.
    # The extension doesn't need an entry: its manifest's host_permissions let it call the API directly.
    cors_origins: list[str] = ["http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
