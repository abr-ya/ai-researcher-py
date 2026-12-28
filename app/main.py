"""The FastAPI application of the service."""

import logging
import sys
from importlib.metadata import PackageNotFoundError, version

from fastapi import Depends, FastAPI

from app.api.demo.math_tutor import router as demo_math_router
from app.api.demo.model_smoke import router as model_smoke_router
from app.api.demo.session import router as demo_router
from app.api.errors import register_error_handlers
from app.api.v1.health import router as health_router
from app.api.v1.router import router as v1_router
from app.core.config import get_settings
from app.core.security import require_api_key
from app.services.demo_testers import SignInThrottle
from app.services.math_tutor_questions import MathTutorQuestions
from app.services.math_tutor_sessions import MathTutorSessions

try:
    API_VERSION = version("ai-researcher")
except PackageNotFoundError:  # the package is installed by `uv sync`
    API_VERSION = "0.0.0"


def create_app() -> FastAPI:
    """Build the application of the service."""
    settings = get_settings()
    _apply_log_level(settings.log_level)

    application = FastAPI(
        title=settings.app_name,
        version=API_VERSION,
        description="API-first service that runs research tasks submitted by users.",
    )
    register_error_handlers(application)
    application.include_router(health_router)
    application.include_router(
        v1_router,
        prefix=settings.api_v1_prefix,
        dependencies=[Depends(require_api_key)],
    )
    application.include_router(
        demo_router,
        dependencies=[Depends(require_api_key)],
    )
    application.include_router(
        model_smoke_router,
        dependencies=[Depends(require_api_key)],
    )
    application.include_router(
        demo_math_router,
        dependencies=[Depends(require_api_key)],
    )

    @application.middleware("http")
    async def disable_private_response_caching(request, call_next):
        response = await call_next(request)
        if (
            request.url.path == "/api/demo/v1/model-smoke"
            or request.url.path.startswith("/api/demo/v1/math-tutor/sessions")
            or request.url.path.startswith(f"{settings.api_v1_prefix}/math-tutor/sessions")
        ):
            response.headers["Cache-Control"] = "no-store"
        return response
    # One throttle per application process, so isolated test apps do not share it.
    application.state.demo_sign_in_throttle = SignInThrottle()
    application.state.math_tutor_sessions = MathTutorSessions()
    application.state.math_tutor_questions = MathTutorQuestions()
    return application


def _apply_log_level(log_level: str) -> None:
    """Set the root logger level and configure an application log handler once."""
    level = getattr(logging, log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        stream=sys.stderr,
    )
    logging.getLogger().setLevel(level)


app = create_app()
