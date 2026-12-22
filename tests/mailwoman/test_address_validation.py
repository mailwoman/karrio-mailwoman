"""Unit tests for Karrio Mailwoman address validation."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import patch

import karrio.core.models as models
import karrio.lib as lib
import karrio.sdk as karrio
import pytest

from karrio.mappers.mailwoman import Settings
from karrio.plugins.mailwoman import create_gateway
from karrio.providers.mailwoman import (
    MailwomanAddressValidationDetails,
    address_validation_request,
    parse_address_validation_response,
)

GEOCODE_ACCEPTED_RESPONSE: dict[str, Any] = {
    "input": "1600 Pennsylvania Ave NW, Washington, DC 20500, US",
    "lat": 38.8976763,
    "lon": -77.0365298,
    "resolution_tier": "address_point",
    "epistemic_status": "designated",
    "uncertainty_m": 15.0,
    "placement": "rooftop",
    "countryCode": "US",
    "house_number": "1600",
    "street": "Pennsylvania Ave NW",
    "locality": "Washington",
    "region": "DC",
    "postcode": "20500",
    "components": {
        "house_number": "1600",
        "street": "Pennsylvania Ave NW",
        "locality": "Washington",
        "region": "DC",
        "postcode": "20500",
    },
    "standardized": {
        "action": "FIX",
        "basis": "address_point",
        "components": {
            "house_number": "1600",
            "street": "PENNSYLVANIA AVE NW",
            "locality": "WASHINGTON",
            "region": "DC",
            "postcode": "20500-0005",
        },
        "formatted": "1600 PENNSYLVANIA AVE NW\nWASHINGTON DC 20500-0005",
        "single_line": "1600 PENNSYLVANIA AVE NW, WASHINGTON DC 20500-0005",
        "lines": ["1600 PENNSYLVANIA AVE NW", "WASHINGTON DC 20500-0005"],
        "standard": "usps-pub28",
        "field_provenance": {
            "house_number": "verified",
            "street": "verified",
            "locality": "verified",
            "region": "verified",
            "postcode": "enriched",
        },
        "corrections": [
            {
                "field": "postcode",
                "from": "20500",
                "to": "20500-0005",
                "kind": "enrichment",
                "source": "nad:us",
                "license": "CC0-1.0",
                "obligations": [],
            }
        ],
        "formatting_changes": [],
        "issues": [],
        "source_text_disagreement": False,
        "record_source": {
            "source": "nad:us",
            "license": "CC0-1.0",
            "obligations": [],
        },
    },
}

STANDARDIZE_RESPONSE: dict[str, Any] = {
    "input": "10 Downing Street, London SW1A 2AA, GB",
    "action": "ACCEPT",
    "basis": "address_point",
    "components": {
        "house_number": "10",
        "street": "Downing Street",
        "locality": "London",
        "postcode": "SW1A 2AA",
    },
    "parsed_components": {
        "house_number": "10",
        "street": "Downing Street",
        "locality": "London",
        "postcode": "SW1A 2AA",
    },
    "formatted": "10 Downing Street\nLONDON\nSW1A 2AA",
    "single_line": "10 Downing Street, LONDON, SW1A 2AA",
    "lines": ["10 Downing Street", "LONDON", "SW1A 2AA"],
    "standard": "national",
    "field_provenance": {
        "house_number": "verified",
        "street": "verified",
        "locality": "verified",
        "postcode": "verified",
    },
    "corrections": [],
    "formatting_changes": [],
    "issues": [
        {
            "code": "unverified_unit",
            "message": "Unit designator could not be verified against the register",
        }
    ],
    "source_text_disagreement": False,
    "record_source": {
        "source": "os:open-uprn",
        "license": "OGL-UK-3.0",
        "obligations": ["attribution"],
    },
    "countryCode": "GB",
    "lat": 51.503396,
    "lon": -0.127764,
    "resolution_tier": "address_point",
    "epistemic_status": "designated",
}


def test_settings_env_and_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MAILWOMAN_URL", raising=False)
    monkeypatch.delenv("MAILWOMAN_API_KEY", raising=False)

    default_settings = Settings()
    assert default_settings.server_url == "http://localhost:9895"
    assert default_settings.resolved_api_key is None
    assert "X-API-Key" not in default_settings.request_headers()

    monkeypatch.setenv("MAILWOMAN_URL", "https://geo.example.com/")
    monkeypatch.setenv("MAILWOMAN_API_KEY", "mw_secret_key")

    env_settings = Settings()
    assert env_settings.server_url == "https://geo.example.com"
    assert env_settings.request_headers()["X-API-Key"] == "mw_secret_key"

    explicit_settings = Settings(
        mailwoman_url="http://10.0.0.5:9895/",
        api_key="explicit_key",
    )
    assert explicit_settings.server_url == "http://10.0.0.5:9895"
    assert explicit_settings.request_headers()["X-API-Key"] == "explicit_key"


def test_geocode_request_construction() -> None:
    settings = Settings(postal_standard="usps-pub28")
    payload = models.AddressValidationRequest(
        address=models.Address(
            street_number="1600",
            address_line1="Pennsylvania Ave NW",
            address_line2="West Wing",
            suite="Suite 100",
            city="Washington",
            state_code="DC",
            postal_code="20500",
            country_code="us",
        ),
        options={"allow_osm_standardization": True},
    )

    serialized = address_validation_request(payload, settings).serialize()
    assert serialized["endpoint"] == "geocode"
    assert serialized["body"] == {
        "address": "1600 Pennsylvania Ave NW, West Wing Suite 100, Washington, DC, 20500, US",
        "include_standardized": True,
        "postal_standard": "usps-pub28",
        "allow_osm_standardization": True,
    }


def test_request_avoids_duplicate_street_number_and_suite() -> None:
    settings = Settings()
    payload = models.AddressValidationRequest(
        address=models.Address(
            street_number="1600",
            address_line1="1600 Pennsylvania Ave NW",
            address_line2="Suite 100",
            suite="Suite 100",
            city="Washington",
            state_code="DC",
            postal_code="20500",
            country_code="US",
        )
    )

    serialized = address_validation_request(payload, settings).serialize()
    assert (
        serialized["body"]["address"]
        == "1600 Pennsylvania Ave NW, Suite 100, Washington, DC, 20500, US"
    )


def test_standardize_request_construction() -> None:
    settings = Settings(endpoint="standardize")
    payload = models.AddressValidationRequest(
        address=models.Address(
            address_line1="10 Downing Street",
            city="London",
            postal_code="SW1A 2AA",
            country_code="gb",
        ),
        options={"postal_standard": "national"},
    )

    serialized = address_validation_request(payload, settings).serialize()
    assert serialized["endpoint"] == "standardize"
    assert serialized["body"] == {
        "address": "10 Downing Street, London, SW1A 2AA, GB",
        "country": "GB",
        "postal_standard": "national",
    }


def test_request_rejects_empty_address_and_bad_endpoint() -> None:
    settings = Settings()
    with pytest.raises(ValueError, match="At least one address field"):
        address_validation_request(
            models.AddressValidationRequest(address=models.Address()),
            settings,
        )

    with pytest.raises(ValueError, match="Unsupported Mailwoman endpoint"):
        address_validation_request(
            models.AddressValidationRequest(
                address=models.Address(address_line1="1 Main St"),
                options={"endpoint": "unknown"},
            ),
            settings,
        )


def test_parse_geocode_success_response() -> None:
    settings = Settings()
    details, messages = parse_address_validation_response(
        lib.Deserializable(GEOCODE_ACCEPTED_RESPONSE, lambda x: x),
        settings,
    )

    assert messages == []
    assert isinstance(details, models.AddressValidationDetails)
    assert isinstance(details, MailwomanAddressValidationDetails)
    assert details.success is True
    assert details.carrier_name == "mailwoman"
    assert details.carrier_id == "mailwoman"
    assert details.complete_address is not None
    assert details.complete_address.address_line1 == "1600 PENNSYLVANIA AVE NW"
    assert details.complete_address.street_number == "1600"
    assert details.complete_address.city == "WASHINGTON"
    assert details.complete_address.state_code == "DC"
    assert details.complete_address.postal_code == "20500-0005"
    assert details.complete_address.country_code == "US"
    assert details.meta["lat"] == pytest.approx(38.8976763)
    assert details.meta["lon"] == pytest.approx(-77.0365298)
    assert details.meta["resolution_tier"] == "address_point"
    assert details.meta["epistemic_status"] == "designated"
    assert details.meta["action"] == "FIX"
    assert details.meta["standard"] == "usps-pub28"
    assert len(details.meta["corrections"]) == 1


def test_parse_standardize_response_with_warning_issue() -> None:
    settings = Settings(endpoint="standardize")
    details, messages = parse_address_validation_response(
        lib.Deserializable(STANDARDIZE_RESPONSE, lambda x: x),
        settings,
    )

    assert details is not None
    assert details.success is True
    assert details.complete_address is not None
    assert details.complete_address.address_line1 == "10 Downing Street"
    assert details.complete_address.postal_code == "SW1A 2AA"
    assert details.complete_address.country_code == "GB"
    assert details.meta["action"] == "ACCEPT"
    assert len(messages) == 1
    assert messages[0].code == "unverified_unit"
    assert messages[0].level == "warning"


def test_parse_abstain_and_unresolved_responses() -> None:
    settings = Settings()
    abstain_payload = {
        "input": "99999 Nonexistent Rd, Nowhere, ZZ",
        "lat": 40.0,
        "lon": -95.0,
        "resolution_tier": "admin",
        "epistemic_status": "inferred",
        "countryCode": "US",
        "components": {"street": "Nonexistent Rd", "locality": "Nowhere"},
        "standardized": {
            "action": "ABSTAIN",
            "basis": "input_only",
            "components": {"street": "Nonexistent Rd", "locality": "Nowhere"},
            "formatted": "Nonexistent Rd\nNowhere",
            "single_line": "Nonexistent Rd, Nowhere",
            "lines": ["Nonexistent Rd", "Nowhere"],
            "standard": "national",
            "field_provenance": {"street": "input", "locality": "input"},
            "corrections": [],
            "formatting_changes": [],
            "issues": [],
            "source_text_disagreement": False,
            "record_source": None,
        },
    }

    details, messages = parse_address_validation_response(
        lib.Deserializable(abstain_payload, lambda x: x),
        settings,
    )
    assert details is not None
    assert details.success is False
    assert details.meta["action"] == "ABSTAIN"
    assert messages == []

    unresolved_payload = {
        "input": "???",
        "lat": None,
        "lon": None,
        "resolution_tier": "admin",
        "epistemic_status": "unresolved",
        "countryCode": None,
        "components": {},
    }
    details2, _ = parse_address_validation_response(
        lib.Deserializable(unresolved_payload, lambda x: x),
        settings,
    )
    assert details2 is not None
    assert details2.success is False
    assert details2.complete_address is None


def test_parse_error_and_invalid_responses() -> None:
    settings = Settings()

    details, messages = parse_address_validation_response(
        lib.Deserializable(
            {
                "error": "osm_standardization_refused",
                "detail": "Disallowed by MAILWOMAN_DATA_POLICY=strict",
                "http_status": 403,
            },
            lambda x: x,
        ),
        settings,
    )
    assert details is None
    assert len(messages) == 1
    assert messages[0].code == "403"
    assert messages[0].level == "error"
    assert "osm_standardization_refused" in messages[0].message

    details_bad, messages_bad = parse_address_validation_response(
        lib.Deserializable("", lambda _: None),
        settings,
    )
    assert details_bad is None
    assert len(messages_bad) == 1
    assert messages_bad[0].code == "invalid_response"


def test_end_to_end_karrio_gateway_validate_address() -> None:
    gateway = create_gateway(
        {
            "mailwoman_url": "http://mailwoman.internal:9895",
            "api_key": "test-token",
        }
    )

    request = karrio.Address.validate(
        models.AddressValidationRequest(
            address=models.Address(
                address_line1="1600 Pennsylvania Ave NW",
                city="Washington",
                state_code="DC",
                postal_code="20500",
                country_code="US",
            )
        )
    )

    raw_response = json.dumps(GEOCODE_ACCEPTED_RESPONSE)
    with patch("karrio.lib.request", return_value=raw_response) as mock_req:
        details, messages = request.from_(gateway).parse()

    assert mock_req.call_count == 1
    kwargs = mock_req.call_args.kwargs
    assert kwargs["url"] == "http://mailwoman.internal:9895/geocode"
    assert kwargs["method"] == "POST"
    assert kwargs["headers"]["X-API-Key"] == "test-token"
    assert kwargs["headers"]["Content-Type"] == "application/json"
    sent_body = json.loads(kwargs["data"])
    assert sent_body["include_standardized"] is True
    assert "1600 Pennsylvania Ave NW" in sent_body["address"]

    assert messages == []
    assert details is not None
    assert details.success is True
    assert details.complete_address.postal_code == "20500-0005"
    serialized = lib.to_dict(details)
    assert serialized["success"] is True
    assert serialized["meta"]["resolution_tier"] == "address_point"
