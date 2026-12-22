"""Karrio Mailwoman provider utilities and base connection settings."""

from __future__ import annotations

import os

import karrio.core as core

DEFAULT_SERVER_URL = "http://localhost:9895"
VALID_ENDPOINTS = ("geocode", "standardize")


class Settings(core.Settings):
    """Base connection settings for a self-hosted Mailwoman server."""

    mailwoman_url: str | None = None
    api_key: str | None = None
    endpoint: str = "geocode"
    postal_standard: str | None = None
    allow_osm_standardization: bool = False
    timeout: int = 10

    @property
    def carrier_name(self) -> str:
        return "mailwoman"

    @property
    def server_url(self) -> str:
        configured = self.mailwoman_url or os.environ.get("MAILWOMAN_URL") or DEFAULT_SERVER_URL
        return configured.strip().rstrip("/")

    @property
    def resolved_api_key(self) -> str | None:
        key = self.api_key if self.api_key is not None else os.environ.get("MAILWOMAN_API_KEY")
        if key is None:
            return None
        cleaned = key.strip()
        return cleaned or None

    def request_headers(self) -> dict[str, str]:
        headers: dict[str, str] = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        api_key = self.resolved_api_key
        if api_key:
            headers["X-API-Key"] = api_key
        return headers
