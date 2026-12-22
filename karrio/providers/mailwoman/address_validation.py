"""Karrio Mailwoman address validation request and response mapping."""

from __future__ import annotations

from typing import Any

import attr
import karrio.core.models as models
import karrio.lib as lib

import karrio.providers.mailwoman.utils as provider_utils

FINE_RESOLUTION_TIERS = frozenset({"address_point", "interpolated"})
VALID_STANDARDIZATION_ACTIONS = frozenset({"ACCEPT", "FIX"})


@attr.s(auto_attribs=True)
class MailwomanAddressValidationDetails(models.AddressValidationDetails):
    """AddressValidationDetails carrying Mailwoman coordinates, tier, and provenance in `meta`."""

    meta: dict[str, Any] = attr.ib(factory=dict)


def _format_address_string(address: models.Address) -> str:
    """Assemble a clean postal address line from Karrio's unified Address model."""
    line1 = (address.address_line1 or "").strip()
    street_number = (address.street_number or "").strip()
    if street_number:
        if not line1:
            line1 = street_number
        elif not line1.lower().startswith(street_number.lower()):
            line1 = f"{street_number} {line1}"

    line2_parts: list[str] = []
    line2 = (address.address_line2 or "").strip()
    suite = (address.suite or "").strip()
    if line2:
        line2_parts.append(line2)
    if suite and suite.lower() not in line2.lower() and suite.lower() not in line1.lower():
        line2_parts.append(suite)

    parts = [
        line1,
        " ".join(line2_parts).strip(),
        (address.city or "").strip(),
        (address.state_code or "").strip(),
        (address.postal_code or "").strip(),
        (address.country_code or "").strip().upper(),
    ]
    return ", ".join(part for part in parts if part)


def address_validation_request(
    payload: models.AddressValidationRequest,
    settings: provider_utils.Settings,
) -> lib.Serializable:
    """Build a Mailwoman `/geocode` or `/standardize` request payload."""
    address = payload.address
    options = payload.options or {}

    address_string = _format_address_string(address)
    if not address_string:
        raise ValueError(
            "At least one address field must be provided (address_line1, city, or postal_code)"
        )

    endpoint = str(options.get("endpoint") or settings.endpoint or "geocode").strip().lower()
    if endpoint not in provider_utils.VALID_ENDPOINTS:
        allowed = ", ".join(provider_utils.VALID_ENDPOINTS)
        raise ValueError(f"Unsupported Mailwoman endpoint '{endpoint}'; expected one of: {allowed}")

    postal_standard = options.get("postal_standard", settings.postal_standard)
    allow_osm = bool(
        options.get("allow_osm_standardization", settings.allow_osm_standardization)
    )
    input_mode = options.get("input_mode")

    if endpoint == "standardize":
        body: dict[str, Any] = {"address": address_string}
        if address.country_code:
            body["country"] = address.country_code.strip().upper()
        if postal_standard:
            body["postal_standard"] = postal_standard
        if allow_osm:
            body["allow_osm_standardization"] = True
        if input_mode:
            body["input_mode"] = input_mode
    else:
        include_standardized = bool(options.get("include_standardized", True))
        body = {
            "address": address_string,
            "include_standardized": include_standardized,
        }
        if postal_standard:
            body["postal_standard"] = postal_standard
        if allow_osm:
            body["allow_osm_standardization"] = True
        if input_mode:
            body["input_mode"] = input_mode
        if options.get("profile"):
            body["profile"] = options["profile"]

    envelope = {
        "endpoint": endpoint,
        "body": body,
    }
    return lib.Serializable(envelope, lib.to_dict)


def _extract_standardized_block(result: dict[str, Any]) -> dict[str, Any] | None:
    nested = result.get("standardized")
    if isinstance(nested, dict):
        return nested
    if "action" in result and "basis" in result:
        return result
    return None


def _build_complete_address(
    result: dict[str, Any],
    standardized: dict[str, Any] | None,
) -> models.Address | None:
    """Convert Mailwoman standardized or parsed components into a Karrio Address."""
    components: dict[str, Any] = {}
    if standardized and isinstance(standardized.get("components"), dict):
        components = standardized["components"]
    elif isinstance(result.get("components"), dict):
        components = result["components"]

    house_number = components.get("house_number") or result.get("house_number")
    street = components.get("street") or result.get("street")
    unit = (
        components.get("unit")
        or components.get("subpremise")
        or components.get("level")
        or result.get("unit")
    )
    building = components.get("building")
    city = (
        components.get("locality")
        or components.get("city")
        or result.get("locality")
        or components.get("dependent_locality")
        or result.get("dependent_locality")
    )
    state_code = (
        components.get("region")
        or components.get("state")
        or result.get("region")
    )
    postal_code = components.get("postcode") or result.get("postcode")
    country_code = result.get("countryCode") or components.get("country")

    address_line1: str | None = None
    if house_number and street:
        if str(street).lower().startswith(str(house_number).lower()):
            address_line1 = str(street)
        else:
            address_line1 = f"{house_number} {street}"
    elif street:
        address_line1 = str(street)
    elif house_number:
        address_line1 = str(house_number)

    line2_parts = [str(part) for part in (building, unit) if part]
    address_line2 = ", ".join(line2_parts) if line2_parts else None

    if not any((address_line1, city, state_code, postal_code, country_code)):
        return None

    return models.Address(
        address_line1=address_line1 or "",
        address_line2=address_line2,
        street_number=str(house_number) if house_number else None,
        suite=str(unit) if unit else None,
        city=str(city) if city else None,
        state_code=str(state_code) if state_code else None,
        postal_code=str(postal_code) if postal_code else None,
        country_code=str(country_code).upper() if country_code else None,
    )


def _is_valid_result(
    result: dict[str, Any],
    standardized: dict[str, Any] | None,
) -> bool:
    epistemic_status = result.get("epistemic_status")
    resolution_tier = result.get("resolution_tier")

    if epistemic_status == "unresolved":
        return False

    if standardized is not None:
        action = standardized.get("action")
        basis = standardized.get("basis")
        if action in VALID_STANDARDIZATION_ACTIONS:
            if basis != "input_only":
                return True
            return resolution_tier in FINE_RESOLUTION_TIERS
        return False

    return resolution_tier in FINE_RESOLUTION_TIERS


def _build_meta(
    result: dict[str, Any],
    standardized: dict[str, Any] | None,
) -> dict[str, Any]:
    meta: dict[str, Any] = {}
    for key in (
        "lat",
        "lon",
        "resolution_tier",
        "epistemic_status",
        "uncertainty_m",
        "placement",
        "countryCode",
        "coordinate_source",
        "attribution",
    ):
        if result.get(key) is not None:
            meta[key] = result[key]

    if standardized is not None:
        for key in (
            "action",
            "basis",
            "standard",
            "formatted",
            "single_line",
            "lines",
            "field_provenance",
            "corrections",
            "formatting_changes",
            "record_source",
            "suggestions",
        ):
            if standardized.get(key) is not None:
                meta[key] = standardized[key]

    return meta


def parse_address_validation_response(
    response: lib.Deserializable[dict],
    settings: provider_utils.Settings,
) -> tuple[models.AddressValidationDetails | None, list[models.Message]]:
    """Parse a Mailwoman `/geocode` or `/standardize` response into Karrio models."""
    result = response.deserialize()
    messages: list[models.Message] = []

    if not isinstance(result, dict):
        messages.append(
            models.Message(
                carrier_name=settings.carrier_name,
                carrier_id=settings.carrier_id,
                message="Mailwoman returned an invalid or empty response",
                code="invalid_response",
                level="error",
            )
        )
        return None, messages

    if result.get("error"):
        detail = result.get("detail")
        error_text = str(result["error"])
        full_message = f"{error_text}: {detail}" if detail else error_text
        http_status = result.get("http_status")
        code = str(http_status) if http_status is not None else error_text
        messages.append(
            models.Message(
                carrier_name=settings.carrier_name,
                carrier_id=settings.carrier_id,
                message=full_message,
                code=code,
                level="error",
                details={
                    k: v
                    for k, v in result.items()
                    if k in ("error", "detail", "http_status")
                },
            )
        )
        return None, messages

    standardized = _extract_standardized_block(result)
    success = _is_valid_result(result, standardized)
    complete_address = _build_complete_address(result, standardized)
    meta = _build_meta(result, standardized)

    if standardized is not None:
        for issue in standardized.get("issues") or []:
            if isinstance(issue, dict):
                messages.append(
                    models.Message(
                        carrier_name=settings.carrier_name,
                        carrier_id=settings.carrier_id,
                        message=str(
                            issue.get("message")
                            or issue.get("code")
                            or "Standardization issue"
                        ),
                        code=str(issue.get("code") or "standardization_issue"),
                        level="warning",
                        details=issue,
                    )
                )

    details = MailwomanAddressValidationDetails(
        carrier_name=settings.carrier_name,
        carrier_id=settings.carrier_id,
        success=success,
        complete_address=complete_address,
        meta=meta,
    )
    return details, messages
