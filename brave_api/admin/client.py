from __future__ import annotations

from typing import ClassVar

from brave_api.admin.models import (
    AdminKeyMe,
    AdminKeyPage,
    ApiKeyPage,
    EmptyQueryParams,
    KeyListQueryParams,
    UsagePage,
    UsageQueryParams,
)
from brave_api.client import HeadersMap, _AsyncBraveTransport, _BraveTransport
from brave_api.constants import BRAVE_ADMIN_API_KEY_ENV_VAR
from brave_api.response import Response

ADMIN_BASE_URL = "https://api.search.brave.com/admin/v1"


class BraveAdmin(_BraveTransport):
    """
    Synchronous client for Brave's read-only Admin API.

    It takes an admin key (from `api_key` or `BRAVE_ADMIN_API_KEY`), which is
    separate from the API keys used for search.
    """

    _default_base_url: ClassVar[str] = ADMIN_BASE_URL
    _api_key_env_var: ClassVar[str] = BRAVE_ADMIN_API_KEY_ENV_VAR

    def _build_auth_headers(self) -> HeadersMap:
        return {"Authorization": f"Bearer {self._get_api_key()}"}

    def me(self, *, api_version: str | None = None) -> Response[AdminKeyMe]:
        """The admin key making the request: its scopes, expiry and organization."""
        return self._request(
            "/me",
            EmptyQueryParams(),
            response_model=AdminKeyMe,
            api_version=api_version,
        )

    def usage(
        self, query: UsageQueryParams, *, api_version: str | None = None
    ) -> Response[UsagePage]:
        """Usage in UTC buckets, oldest first. Requires the `usage:read` scope."""
        return self._request(
            "/usage", query, response_model=UsagePage, api_version=api_version
        )

    def api_keys(
        self,
        query: KeyListQueryParams | None = None,
        *,
        api_version: str | None = None,
    ) -> Response[ApiKeyPage]:
        """The organization's search API keys. Requires `api_keys:read`."""
        return self._request(
            "/api_keys",
            query or KeyListQueryParams(),
            response_model=ApiKeyPage,
            api_version=api_version,
        )

    def admin_keys(
        self,
        query: KeyListQueryParams | None = None,
        *,
        api_version: str | None = None,
    ) -> Response[AdminKeyPage]:
        """The organization's admin keys. Requires `admin_keys:read`."""
        return self._request(
            "/admin_keys",
            query or KeyListQueryParams(),
            response_model=AdminKeyPage,
            api_version=api_version,
        )


class AsyncBraveAdmin(_AsyncBraveTransport):
    """
    Async client for Brave's read-only Admin API.

    It takes an admin key (from `api_key` or `BRAVE_ADMIN_API_KEY`), which is
    separate from the API keys used for search.
    """

    _default_base_url: ClassVar[str] = ADMIN_BASE_URL
    _api_key_env_var: ClassVar[str] = BRAVE_ADMIN_API_KEY_ENV_VAR

    def _build_auth_headers(self) -> HeadersMap:
        return {"Authorization": f"Bearer {self._get_api_key()}"}

    async def me(self, *, api_version: str | None = None) -> Response[AdminKeyMe]:
        """The admin key making the request: its scopes, expiry and organization."""
        return await self._request(
            "/me", EmptyQueryParams(), AdminKeyMe, api_version=api_version
        )

    async def usage(
        self, query: UsageQueryParams, *, api_version: str | None = None
    ) -> Response[UsagePage]:
        """Usage in UTC buckets, oldest first. Requires the `usage:read` scope."""
        return await self._request("/usage", query, UsagePage, api_version=api_version)

    async def api_keys(
        self,
        query: KeyListQueryParams | None = None,
        *,
        api_version: str | None = None,
    ) -> Response[ApiKeyPage]:
        """The organization's search API keys. Requires `api_keys:read`."""
        return await self._request(
            "/api_keys",
            query or KeyListQueryParams(),
            ApiKeyPage,
            api_version=api_version,
        )

    async def admin_keys(
        self,
        query: KeyListQueryParams | None = None,
        *,
        api_version: str | None = None,
    ) -> Response[AdminKeyPage]:
        """The organization's admin keys. Requires `admin_keys:read`."""
        return await self._request(
            "/admin_keys",
            query or KeyListQueryParams(),
            AdminKeyPage,
            api_version=api_version,
        )
