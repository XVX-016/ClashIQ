from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.session import get_db_session
from backend.app.models.rating import PlayerRatingSystem

router = APIRouter(prefix="/players", tags=["players"])


@router.get("/{player_tag}/rating")
async def get_player_rating(
    player_tag: str,
    db_session: AsyncSession = Depends(get_db_session),
) -> dict:
    rating_system = PlayerRatingSystem()
    try:
        return await rating_system.get_rating(player_tag, db_session)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
