from __future__ import annotations

import asyncio
import sys
from pathlib import Path

assert sys.version_info[:2] == (3, 10), (
    f"Expected Python 3.10, got {sys.version_info[:2]}"
)

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.main import app, health


async def _run() -> None:
    payload = await health()
    assert payload["status"] == "ok"
    assert payload["version"] == "1.0.0"

    routes = {route.path for route in app.routes}
    required_routes = {
        "/health",
        "/ingest/clan/{clan_tag}",
        "/ingest/war/{clan_tag}",
        "/wars/{war_id}/forecast",
        "/wars/{war_id}/matchups",
        "/wars/{war_id}/report",
        "/wars/{war_id}/roster",
        "/wars/{war_id}/finalize",
        "/players/{player_tag}/rating",
    }
    missing = sorted(required_routes - routes)
    assert not missing, f"Missing expected routes: {missing}"


if __name__ == "__main__":
    asyncio.run(_run())
    print("ClashIQ backend smoke test passed.")
