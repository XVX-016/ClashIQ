from dataclasses import dataclass
from functools import lru_cache
import os

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/clashiq",
    )
    coc_api_token: str = os.getenv("COC_API_TOKEN", "")
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    coc_base_url: str = "https://api.clashofclans.com/v1"
    coc_timeout_seconds: float = 20.0
    coc_max_retries: int = 4
    coc_backoff_base_seconds: float = 1.0
    player_fetch_concurrency: int = 8
    cwl_war_fetch_concurrency: int = 4
    rating_seed_floor: float = 1000.0
    rating_seed_ceiling: float = 2000.0


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
