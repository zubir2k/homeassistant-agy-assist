"""Tests for Antigravity Assist diagnostics."""

from __future__ import annotations

from homeassistant.components.diagnostics import REDACTED
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.agy_assist.const import CONF_API_TOKEN, CONF_BRIDGE_URL
from custom_components.agy_assist.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import TEST_API_TOKEN, TEST_BRIDGE_URL


async def test_diagnostics_redacts_secrets(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Test diagnostics redacts Bearer token and Bridge URL."""
    aioclient_mock.get(
        f"{TEST_BRIDGE_URL}/health",
        json={"ok": True, "antigravity_running": True, "default_model": "flash"},
    )
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    diag = await async_get_config_entry_diagnostics(hass, mock_config_entry)

    assert diag["entry"]["data"][CONF_API_TOKEN] == REDACTED
    assert diag["entry"]["data"][CONF_BRIDGE_URL] == REDACTED
    assert diag["coordinator"]["health"]["antigravity_running"] is True
    assert TEST_API_TOKEN not in str(diag)
    assert TEST_BRIDGE_URL not in str(diag)
