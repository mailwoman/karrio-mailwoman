"""Karrio Mailwoman client mapper."""

from __future__ import annotations

from typing import Any

import karrio.api.mapper as mapper
import karrio.core.models as models
import karrio.lib as lib
import karrio.mappers.mailwoman.settings as provider_settings
import karrio.providers.mailwoman as provider


class Mapper(mapper.Mapper):
    settings: provider_settings.Settings

    def create_address_validation_request(self, payload: models.AddressValidationRequest) -> lib.Serializable:
        return provider.address_validation_request(payload, self.settings)

    def parse_address_validation_response(
        self, response: lib.Deserializable[dict[str, Any]]
    ) -> tuple[models.AddressValidationDetails | None, list[models.Message]]:
        return provider.parse_address_validation_response(response, self.settings)
