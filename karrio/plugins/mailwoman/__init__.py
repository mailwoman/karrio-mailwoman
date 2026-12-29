"""Mailwoman address validation plugin metadata for Karrio."""

from __future__ import annotations

from typing import Any

import karrio.api.hooks as hooks
import karrio.core.utils as utils
from karrio.api.gateway import Gateway
from karrio.core.metadata import PluginMetadata
from karrio.mappers.mailwoman.mapper import Mapper
from karrio.mappers.mailwoman.proxy import Proxy
from karrio.mappers.mailwoman.settings import Settings

METADATA = PluginMetadata(
    id="mailwoman",
    label="Mailwoman",
    description=("Validate, standardize, and geocode postal addresses using a self-hosted Mailwoman server."),
    status="production-ready",
    service_type="LSP",
    Mapper=Mapper,
    Proxy=Proxy,
    Settings=Settings,
    website="https://mailwoman.post",
    documentation="https://github.com/mailwoman/karrio-mailwoman",
    system_config={
        "MAILWOMAN_URL": (
            "http://localhost:9895",
            "Base URL of the self-hosted Mailwoman HTTP server",
            str,
        ),
        "MAILWOMAN_API_KEY": (
            "",
            "Optional X-API-Key header value for Mailwoman authentication",
            str,
        ),
    },
)


def create_gateway(
    settings: Settings | dict[str, Any] | None = None,
    *,
    tracer: utils.Tracer | None = None,
    cache: utils.Cache | None = None,
    system_config: utils.SystemConfig | None = None,
) -> Gateway:
    """Create a Karrio Gateway wired to the Mailwoman LSP plugin."""
    if isinstance(settings, Settings):
        resolved_settings = settings
    elif isinstance(settings, dict):
        resolved_settings = Settings(**settings)
    else:
        resolved_settings = Settings()

    resolved_tracer = tracer or utils.Tracer()
    resolved_settings.tracer = resolved_tracer
    resolved_settings.cache = cache or utils.Cache()
    resolved_settings.system_config = system_config or utils.SystemConfig()

    return Gateway(
        tracer=resolved_tracer,
        is_hub=False,
        mapper=Mapper(resolved_settings),
        proxy=Proxy(resolved_settings),
        hooks=hooks.Hooks(resolved_settings),
        settings=resolved_settings,
    )


__all__ = ["METADATA", "Mapper", "Proxy", "Settings", "create_gateway"]
