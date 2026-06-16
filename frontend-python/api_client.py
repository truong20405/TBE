from __future__ import annotations

from typing import Any

import httpx

from config import AppConfig


class ApiError(RuntimeError):
    def __init__(self, message: str, status_code: int = 0):
        super().__init__(message)
        self.status_code = status_code


class ApiClient:
    def __init__(self, config: AppConfig):
        self.config = config
        self.token = ""

    async def _request(
        self,
        method: str,
        url: str,
        *,
        authenticated: bool = False,
        **kwargs: Any,
    ) -> Any:
        headers = dict(kwargs.pop("headers", {}))
        if authenticated and self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        try:
            async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
                response = await client.request(
                    method,
                    url,
                    headers=headers,
                    **kwargs,
                )
        except httpx.RequestError as error:
            raise ApiError(f"Cannot connect to service: {error}") from error

        if response.status_code >= 400:
            try:
                payload = response.json()
                message = (
                    payload.get("error")
                    or payload.get("title")
                    or payload.get("detail")
                    or str(payload)
                )
            except ValueError:
                message = response.text or f"HTTP {response.status_code}"
            raise ApiError(str(message), response.status_code)

        if response.status_code == 204:
            return None
        return response.json()

    async def register(
        self,
        display_name: str,
        email: str,
        password: str,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"{self.config.backend_url}/api/auth/register",
            json={
                "displayName": display_name,
                "email": email,
                "password": password,
            },
        )

    async def login(self, email: str, password: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"{self.config.backend_url}/api/auth/login",
            json={"email": email, "password": password},
        )

    async def google_login(self, token: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"{self.config.backend_url}/api/auth/google",
            json={"token": token},
        )

    async def me(self) -> dict[str, Any]:
        return await self._request(
            "GET",
            f"{self.config.backend_url}/api/auth/me",
            authenticated=True,
        )

    async def search(self, query: str) -> list[dict[str, Any]]:
        payload = await self._request(
            "GET",
            f"{self.config.youtube_service_url}/api/search",
            params={"q": query, "limit": 20},
        )
        return payload.get("results", [])

    async def stream(self, video_id: str) -> dict[str, Any]:
        return await self._request(
            "GET",
            f"{self.config.youtube_service_url}/api/stream/{video_id}",
        )

    async def favorites(self) -> list[dict[str, Any]]:
        return await self._request(
            "GET",
            f"{self.config.backend_url}/api/user/favorites",
            authenticated=True,
        )

    async def add_favorite(self, track: dict[str, Any]) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"{self.config.backend_url}/api/user/favorites",
            authenticated=True,
            json=track_payload(track),
        )

    async def remove_favorite(self, video_id: str) -> None:
        await self._request(
            "DELETE",
            f"{self.config.backend_url}/api/user/favorites/{video_id}",
            authenticated=True,
        )

    async def recent(self) -> list[dict[str, Any]]:
        return await self._request(
            "GET",
            f"{self.config.backend_url}/api/user/recent",
            authenticated=True,
        )

    async def add_recent(self, track: dict[str, Any]) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"{self.config.backend_url}/api/user/recent",
            authenticated=True,
            json=track_payload(track),
        )

    async def search_history(self) -> list[dict[str, Any]]:
        return await self._request(
            "GET",
            f"{self.config.backend_url}/api/user/search-history",
            authenticated=True,
        )

    async def add_search_history(self, query: str) -> None:
        await self._request(
            "POST",
            f"{self.config.backend_url}/api/user/search-history",
            authenticated=True,
            json={"query": query},
        )

    async def clear_search_history(self) -> None:
        await self._request(
            "DELETE",
            f"{self.config.backend_url}/api/user/search-history",
            authenticated=True,
        )

    async def admin_users(self) -> list[dict[str, Any]]:
        return await self._request(
            "GET",
            f"{self.config.backend_url}/api/admin/users",
            authenticated=True,
        )

    async def admin_stats(self) -> dict[str, Any]:
        return await self._request(
            "GET",
            f"{self.config.backend_url}/api/admin/stats",
            authenticated=True,
        )

    async def change_role(
        self,
        user_id: str,
        role: str,
    ) -> dict[str, Any]:
        return await self._request(
            "PATCH",
            f"{self.config.backend_url}/api/admin/users/{user_id}/role",
            authenticated=True,
            json={"role": role},
        )

    async def delete_user(self, user_id: str) -> None:
        await self._request(
            "DELETE",
            f"{self.config.backend_url}/api/admin/users/{user_id}",
            authenticated=True,
        )


def track_payload(track: dict[str, Any]) -> dict[str, str]:
    return {
        "videoId": str(track.get("videoId") or track.get("id") or ""),
        "title": str(track.get("title") or ""),
        "channel": str(track.get("channel") or ""),
        "thumbnail": str(track.get("thumbnail") or ""),
        "duration": str(track.get("duration") or ""),
    }
