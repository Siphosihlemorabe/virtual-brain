"""Creates the API. Run: uv run uvicorn vb.main:app --reload (from backend/)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from vb.accounts import api as accounts_api
from vb.accounts.auth import check_auth_config
from vb.agents import api as agents_api
from vb.capture import api as capture_api
from vb.core import health
from vb.core.config import Settings, get_settings
from vb.courses import api as courses_api
from vb.learning import api as learning_api
from vb.library import api as library_api
from vb.llm.service import check_prompt_pins
from vb.notes import api as notes_api
from vb.privacy import api as privacy_api
from vb.quiz import api as quiz_api


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    check_auth_config(settings)  # refuses to start a prod app with the dev login
    check_prompt_pins(settings)  # refuses a pin to an unknown prompt or version
    app = FastAPI(title="Virtual Brain", version="0.1.0", description=f"Environment: {settings.environment}")
    # Browsers block calls from other web addresses unless the API allows them; allow only the listed origins.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "Authorization"],
    )
    app.include_router(health.router, prefix="/v1")
    app.include_router(accounts_api.router, prefix="/v1")
    app.include_router(courses_api.router, prefix="/v1")
    app.include_router(agents_api.router, prefix="/v1")
    app.include_router(quiz_api.router, prefix="/v1")
    app.include_router(learning_api.router, prefix="/v1")
    app.include_router(capture_api.router, prefix="/v1")
    app.include_router(notes_api.router, prefix="/v1")
    app.include_router(library_api.router, prefix="/v1")
    app.include_router(privacy_api.router, prefix="/v1")
    return app


app = create_app()
