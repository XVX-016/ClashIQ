from __future__ import annotations

import asyncio
from typing import Any
from urllib.parse import quote

import httpx

from backend.app.settings import get_settings


class CoCError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        endpoint: str | None = None,
        body: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.endpoint = endpoint
        self.body = body

    def __str__(self) -> str:
        detail = self.message
        if self.status_code is not None:
            detail = f"{detail} (status={self.status_code})"
        if self.endpoint:
            detail = f"{detail} endpoint={self.endpoint}"
        return detail


class CoCIPBlockedError(CoCError):
    pass


class CoCPrivateError(CoCError):
    pass


class CoCNotFoundError(CoCError):
    pass


class CoCRateLimitError(CoCError):
    pass


CocApiError = CoCError
CocNotInWarError = CoCNotFoundError
CocPrivateDataError = CoCPrivateError
CocRateLimitError = CoCRateLimitError


class ClashOfClansClient:
    def __init__(
        self,
        *,
        token: str | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
    ) -> None:
        settings = get_settings()
        self._token = token or settings.coc_api_token
        if not self._token:
            raise ValueError("COC_API_TOKEN is required to initialize ClashOfClansClient")

        self._max_retries = max_retries if max_retries is not None else settings.coc_max_retries
        self._backoff_base = settings.coc_backoff_base_seconds
        self._client = httpx.AsyncClient(
            base_url=settings.coc_base_url,
            timeout=timeout if timeout is not None else settings.coc_timeout_seconds,
            headers={
                "Authorization": f"Bearer {self._token}",
                "Accept": "application/json",
            },
        )

    async def __aenter__(self) -> "ClashOfClansClient":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._client.aclose()

    async def get_player(self, player_tag: str) -> dict[str, Any]:
        return await self._request_json(f"/players/{self._encode_tag(player_tag)}")

    async def get_clan(self, clan_tag: str) -> dict[str, Any]:
        return await self._request_json(f"/clans/{self._encode_tag(clan_tag)}")

    async def search_clans(self, name: str, *, limit: int = 10) -> dict[str, Any]:
        return await self._request_json(
            "/clans",
            params={
                "name": name,
                "limit": max(1, min(limit, 50)),
            },
        )

    async def get_current_war(self, clan_tag: str) -> dict[str, Any]:
        return await self._request_json(
            f"/clans/{self._encode_tag(clan_tag)}/currentwar",
            not_found_error=CocNotInWarError,
            not_found_message="Clan is not currently in a regular war",
        )

    async def get_league_group(self, clan_tag: str) -> dict[str, Any]:
        return await self._request_json(
            f"/clans/{self._encode_tag(clan_tag)}/currentwar/leaguegroup",
            not_found_error=CocNotInWarError,
            not_found_message="Clan is not currently in a league group",
        )

    async def get_league_war(self, war_tag: str) -> dict[str, Any]:
        return await self._request_json(
            f"/clanwarleagues/wars/{self._encode_tag(war_tag)}",
            not_found_error=CocNotInWarError,
            not_found_message="League war was not found",
        )

    @staticmethod
    def _encode_tag(tag: str) -> str:
        return quote(tag, safe="")

    async def _request_json(
        self,
        endpoint: str,
        *,
        params: dict[str, Any] | None = None,
        not_found_error: type[CoCError] = CoCError,
        not_found_message: str = "Clash of Clans API resource was not found",
    ) -> dict[str, Any]:
        last_rate_limit_error: CoCRateLimitError | None = None

        for attempt in range(self._max_retries + 1):
            try:
                response = await self._client.get(endpoint, params=params)
            except httpx.HTTPError as exc:
                raise CoCError(
                    "Clash of Clans API transport error",
                    endpoint=endpoint,
                    body=str(exc),
                ) from exc

            if response.status_code == 200:
                return response.json()

            if response.status_code == 404:
                raise not_found_error(
                    not_found_message,
                    status_code=response.status_code,
                    endpoint=endpoint,
                    body=response.text[:500],
                )

            if response.status_code == 403:
                response_body = response.text[:500]
                lowered_body = response_body.lower()
                if "ipnotallowed" in lowered_body or "accessdenied" in lowered_body:
                    raise CoCIPBlockedError(
                        "CoC API key IP mismatch. Your server IP is not whitelisted. "
                        "Go to developer.clashofclans.com and create a new key "
                        f"with your current IP. endpoint={endpoint}",
                        status_code=response.status_code,
                        endpoint=endpoint,
                        body=response_body,
                    )
                raise CoCPrivateError(
                    f"Clan is private or inaccessible (status=403) endpoint={endpoint}",
                    status_code=response.status_code,
                    endpoint=endpoint,
                    body=response_body,
                )

            if response.status_code == 429:
                retry_after_header = response.headers.get("Retry-After")
                wait_seconds = self._backoff_base * (2**attempt)
                if retry_after_header:
                    try:
                        wait_seconds = float(retry_after_header)
                    except ValueError:
                        wait_seconds = self._backoff_base * (2**attempt)

                last_rate_limit_error = CoCRateLimitError(
                    "Clash of Clans API rate limit exceeded",
                    status_code=response.status_code,
                    endpoint=endpoint,
                    body=response.text[:500],
                )
                if attempt >= self._max_retries:
                    break
                await asyncio.sleep(wait_seconds)
                continue

            raise CoCError(
                "Clash of Clans API request failed",
                status_code=response.status_code,
                endpoint=endpoint,
                body=response.text[:500],
            )

        if last_rate_limit_error is not None:
            raise last_rate_limit_error
        raise CoCError("Clash of Clans API request failed without a response", endpoint=endpoint)
