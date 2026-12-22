"""Karrio Mailwoman provider exports."""

from karrio.providers.mailwoman.address_validation import (
    MailwomanAddressValidationDetails,
    address_validation_request,
    parse_address_validation_response,
)

__all__ = [
    "MailwomanAddressValidationDetails",
    "address_validation_request",
    "parse_address_validation_response",
]
