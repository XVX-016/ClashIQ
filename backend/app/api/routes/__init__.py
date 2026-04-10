from fastapi import APIRouter

from backend.app.api.routes.clans import router as clans_router
from backend.app.api.routes.players import router as players_router
from backend.app.api.routes.wars import router as wars_router

api_router = APIRouter()
api_router.include_router(clans_router)
api_router.include_router(players_router)
api_router.include_router(wars_router)
