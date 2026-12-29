# karrio-mailwoman

Karrio address validation plugin (`service_type="LSP"`) powered by a self-hosted [Mailwoman](https://mailwoman.post) server — the offline address intelligence platform for parsing, geocoding, and record matching.

## Features

- Native Karrio plugin discovery via the `karrio.plugins` entry-point group (`karrio.plugins.mailwoman:METADATA`).
- Calls Mailwoman `POST /geocode` (with `include_standardized: true`) or `POST /standardize` with zero external HTTP dependencies beyond Karrio's built-in transport.
- Maps Mailwoman's `StandardizedAddressProjection` (`ACCEPT`, `FIX`, `CONFIRM`, `ABSTAIN`) and parsed components onto Karrio's `AddressValidationDetails` and `Address` models.
- Preserves coordinates (`lat`, `lon`), `resolution_tier`, `epistemic_status`, `uncertainty_m`, field provenance, and register corrections in `details.meta`.
- Self-hosted with zero per-validation API fees and no third-party coordinate-storage restrictions.

## Installation

```bash
pip install karrio-mailwoman
```

Start a Mailwoman HTTP server (defaults to `http://localhost:9895`):

```bash
mailwoman serve --port 9895
```

## Configuration

| Environment variable | Setting field | Default | Description |
| --- | --- | --- | --- |
| `MAILWOMAN_URL` | `mailwoman_url` | `http://localhost:9895` | Base URL of the Mailwoman HTTP server |
| `MAILWOMAN_API_KEY` | `api_key` | *(none)* | Optional `X-API-Key` header for authenticated deployments |
| — | `endpoint` | `geocode` | Endpoint to call: `geocode` (`POST /geocode`) or `standardize` (`POST /standardize`) |
| — | `postal_standard` | *(none)* | Optional postal profile (`national`, `usps-pub28`, `afnor-nf-z-10-011`, `din-5008`, `upu-s42`) |
| — | `allow_osm_standardization` | `false` | Opt-in flag forwarding `allow_osm_standardization: true` to Mailwoman |
| — | `timeout` | `10` | HTTP timeout in seconds |

## Usage

When installed in a Karrio environment, Karrio discovers the plugin automatically through the `karrio.plugins` entry-point group (`karrio.references.collect_lsp_plugins_data()["mailwoman"]`).

You can also invoke it directly with the Karrio SDK:

```python
import karrio.core.models as models
import karrio.sdk as karrio
from karrio.plugins.mailwoman import create_gateway

gateway = create_gateway(
    {
        "mailwoman_url": "http://localhost:9895",
        # "api_key": "your-key",  # optional; also read from MAILWOMAN_API_KEY
        # "postal_standard": "usps-pub28",
    }
)

details, messages = (
    karrio.Address.validate(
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
    .from_(gateway)
    .parse()
)

print(details.success)  # True
print(details.complete_address)  # Standardized Karrio Address
print(details.meta)  # lat, lon, resolution_tier, epistemic_status, action, corrections
```

To call `POST /standardize` for a single request, pass `options={"endpoint": "standardize"}` on `AddressValidationRequest` (or set `endpoint="standardize"` on `Settings`).

## Validation verdict semantics

- When Mailwoman returns a `standardized` projection (default `POST /geocode` with `include_standardized: true`, or `POST /standardize`):
  - `success` is `True` when `action` is `ACCEPT` or `FIX`, `epistemic_status != "unresolved"`, and the match is backed by a register/street/admin basis (or a fine `address_point` / `interpolated` coordinate).
  - `success` is `False` for `CONFIRM`, `ABSTAIN`, or `epistemic_status == "unresolved"`.
- When `include_standardized` is disabled on `POST /geocode`, `success` is `True` when `resolution_tier` is `address_point` or `interpolated` and `epistemic_status != "unresolved"`.
- Standardization diagnostics in `issues[]` are surfaced as Karrio warning `Message` entries.

## Development

```bash
pip install -e ".[dev]"
ruff check .
pytest
```

## License

MIT — see [LICENSE](LICENSE).
