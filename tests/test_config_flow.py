"""Tests for Antigravity Assist config, reauth, reconfigure, and subentry flows."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.agy_assist.const import (
    CONF_API_TOKEN,
    CONF_BACKEND,
    CONF_BRIDGE_URL,
    CONF_MODEL,
    CONF_REUSE_CONVERSATION,
    CONF_TIMEOUT,
    DOMAIN,
)

from .conftest import TEST_API_TOKEN, TEST_BRIDGE_URL


async def test_user_flow_success_and_duplicate_abort(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Test two-step user + profile flow and duplicate bridge URL abort."""
    aioclient_mock.get(
        f"{TEST_BRIDGE_URL}/v1/ping",
        json={"ok": True, "models": ["default", "flash_lite", "flash", "pro"]},
    )
    aioclient_mock.get(
        f"{TEST_BRIDGE_URL}/health",
        json={"ok": True, "antigravity_running": True, "default_model": "flash"},
    )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_BRIDGE_URL: f"  {TEST_BRIDGE_URL}/  ",
            CONF_API_TOKEN: f" {TEST_API_TOKEN} ",
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "profile"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_BACKEND: "desktop",
            CONF_MODEL: "flash",
            CONF_TIMEOUT: 60,
            CONF_REUSE_CONVERSATION: True,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        CONF_BRIDGE_URL: TEST_BRIDGE_URL,
        CONF_API_TOKEN: TEST_API_TOKEN,
    }
    await hass.async_block_till_done()

    # Duplicate bridge URL (case-insensitive) aborts
    dup = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    dup = await hass.config_entries.flow.async_configure(
        dup["flow_id"],
        {
            CONF_BRIDGE_URL: TEST_BRIDGE_URL.upper(),
            CONF_API_TOKEN: TEST_API_TOKEN,
        },
    )
    assert dup["type"] is FlowResultType.ABORT
    assert dup["reason"] == "already_configured"


async def test_user_flow_errors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Test invalid_auth (401/403) and cannot_connect (502 / non-JSON)."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    aioclient_mock.get(f"{TEST_BRIDGE_URL}/v1/ping", status=401)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_BRIDGE_URL: TEST_BRIDGE_URL, CONF_API_TOKEN: "bad"},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}

    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{TEST_BRIDGE_URL}/v1/ping", status=403)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_BRIDGE_URL: TEST_BRIDGE_URL, CONF_API_TOKEN: "forbidden"},
    )
    assert result["errors"] == {"base": "invalid_auth"}

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        f"{TEST_BRIDGE_URL}/v1/ping", status=200, text="<html>not json</html>"
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_BRIDGE_URL: TEST_BRIDGE_URL, CONF_API_TOKEN: TEST_API_TOKEN},
    )
    assert result["errors"] == {"base": "cannot_connect"}


async def test_reauth_and_reconfigure_flows(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Test reauth token update and reconfigure URL update preserving token."""
    aioclient_mock.get(
        f"{TEST_BRIDGE_URL}/health",
        json={"ok": True, "antigravity_running": True, "default_model": "flash"},
    )
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    # Reauth
    mock_config_entry.async_start_reauth(hass)
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert len(flows) == 1

    aioclient_mock.get(f"{TEST_BRIDGE_URL}/v1/ping", json={"ok": True})
    res = await hass.config_entries.flow.async_configure(
        flows[0]["flow_id"], {CONF_API_TOKEN: "rotated-token"}
    )
    assert res["type"] is FlowResultType.ABORT
    assert res["reason"] == "reauth_successful"
    assert mock_config_entry.data[CONF_API_TOKEN] == "rotated-token"

    # Reconfigure URL without re-entering token
    new_url = "http://192.0.2.99:8766"
    aioclient_mock.get(f"{new_url}/v1/ping", json={"ok": True})
    aioclient_mock.get(
        f"{new_url}/health",
        json={"ok": True, "antigravity_running": True, "default_model": "flash"},
    )
    reconf = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": mock_config_entry.entry_id,
        },
    )
    assert reconf["type"] is FlowResultType.FORM
    assert reconf["step_id"] == "reconfigure"

    reconf = await hass.config_entries.flow.async_configure(
        reconf["flow_id"], {CONF_BRIDGE_URL: new_url}
    )
    assert reconf["type"] is FlowResultType.ABORT
    assert reconf["reason"] == "reconfigure_successful"
    assert mock_config_entry.data[CONF_BRIDGE_URL] == new_url
    assert mock_config_entry.data[CONF_API_TOKEN] == "rotated-token"
    assert mock_config_entry.unique_id == new_url.lower()
