"""Versioned router of the service."""

from fastapi import APIRouter

from app.api.v1.research import router as research_router

router = APIRouter()
router.include_router(research_router)
