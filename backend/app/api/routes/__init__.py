from fastapi import APIRouter

from backend.app.api.routes.health import router as health_router
from backend.app.api.routes.players import router as players_router
from backend.app.api.routes.wars import router as wars_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(players_router)
api_router.include_router(wars_router)
