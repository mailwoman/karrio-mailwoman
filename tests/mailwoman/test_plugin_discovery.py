"""Tests for Karrio plugin metadata and entry-point discovery."""

from __future__ import annotations

import importlib.metadata

import karrio.references as references
from karrio.core.metadata import PluginMetadata

from karrio.mappers.mailwoman import Mapper, Proxy, Settings
from karrio.plugins.mailwoman import METADATA, create_gateway


def test_metadata_contract() -> None:
    assert isinstance(METADATA, PluginMetadata)
    assert METADATA.id == "mailwoman"
    assert METADATA.label == "Mailwoman"
    assert METADATA.service_type == "LSP"
    assert METADATA.Mapper is Mapper
    assert METADATA.Proxy is Proxy
    assert METADATA.Settings is Settings
    assert METADATA.is_lsp() is True
    assert METADATA.is_address_validator() is True
    assert METADATA.supports_address_validation is True
    assert METADATA.is_carrier() is False
    assert "MAILWOMAN_URL" in (METADATA.system_config or {})
    assert "MAILWOMAN_API_KEY" in (METADATA.system_config or {})


def test_entrypoint_discovery() -> None:
    eps = importlib.metadata.entry_points(group="karrio.plugins")
    mailwoman_eps = [ep for ep in eps if ep.name == "mailwoman"]
    assert len(mailwoman_eps) == 1
    loaded = mailwoman_eps[0].load()
    assert loaded is METADATA


def test_karrio_registry_and_gateway_creation() -> None:
    references.import_extensions()
    assert "mailwoman" in references.PLUGIN_METADATA
    assert "mailwoman" in references.LSP_PLUGINS
    assert references.FAILED_IMPORTS == {}

    lsp_plugins = references.collect_lsp_plugins_data()
    assert "mailwoman" in lsp_plugins
    assert references.LSP_PLUGINS["mailwoman"].is_address_validator() is True
    assert references.detect_proxy_methods(Proxy) == ["validate_address"]

    gateway = create_gateway({"mailwoman_url": "http://127.0.0.1:9895/"})
    assert gateway.settings.carrier_name == "mailwoman"
    assert gateway.settings.carrier_id == "mailwoman"
    assert gateway.settings.server_url == "http://127.0.0.1:9895"
    assert "validate_address" in gateway.proxy_methods
