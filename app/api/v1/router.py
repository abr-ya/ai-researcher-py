"""Versioned router of the service."""

from fastapi import APIRouter

from app.api.v1.math_tutor import router as math_tutor_router
from app.api.v1.movie_research import router as movie_research_router
from app.api.v1.research import router as research_router

router = APIRouter()
router.include_router(research_router)
router.include_router(math_tutor_router)
router.include_router(movie_research_router)
