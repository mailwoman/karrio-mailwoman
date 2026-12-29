"""Karrio Mailwoman HTTP proxy."""

from __future__ import annotations

from typing import Any

import karrio.api.proxy as proxy
import karrio.lib as lib
import karrio.mappers.mailwoman.settings as provider_settings


class Proxy(proxy.Proxy):
    settings: provider_settings.Settings

    def validate_address(self, request: lib.Serializable) -> lib.Deserializable[dict[str, Any]]:
        """Validate an address via Mailwoman `POST /geocode` or `POST /standardize`."""
        payload = request.serialize()
        endpoint = payload["endpoint"]
        body = payload["body"]

        response = lib.request(
            url=f"{self.settings.server_url}/{endpoint}",
            data=lib.to_json(body),
            headers=self.settings.request_headers(),
            trace=self.trace_as("json"),
            method="POST",
            timeout=self.settings.timeout,
            on_error=lib.error_decoder,
        )

        return lib.Deserializable(response, lib.to_dict)
