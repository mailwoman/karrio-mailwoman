"""Karrio Mailwoman connection settings."""

from __future__ import annotations

import attr

import karrio.providers.mailwoman.utils as provider_utils


@attr.s(auto_attribs=True)
class Settings(provider_utils.Settings):
    """Mailwoman connection settings for Karrio."""

    mailwoman_url: str | None = None
    api_key: str | None = None
    endpoint: str = "geocode"
    postal_standard: str | None = None
    allow_osm_standardization: bool = False
    timeout: int = 10

    carrier_id: str = "mailwoman"
