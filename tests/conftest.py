"""Fixtures for Antigravity Assist tests."""

from __future__ import annotations

try:
    import pycares

    if hasattr(pycares, "_shutdown_manager"):
        pycares._shutdown_manager.start()
    else:
        pycares.Channel()
except Exception:
    pass

try:
    import habluetooth.util as _hbt_util

    if not hasattr(_hbt_util, "recover_adapter"):
        _hbt_util.recover_adapter = lambda *_args, **_kwargs: None
except Exception:
    pass

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.agy_assist.const import (
    CONF_API_TOKEN,
    CONF_BACKEND,
    CONF_BRIDGE_URL,
    CONF_MODEL,
    CONF_REUSE_CONVERSATION,
    CONF_TIMEOUT,
    DEFAULT_PROFILE_NAME,
    DOMAIN,
    SUBENTRY_TYPE_PROFILE,
)

TEST_BRIDGE_URL = "http://192.0.2.50:8766"
TEST_API_TOKEN = "super-secret-agy-bridge-token"


@pytest.fixture(autouse=True)
async def auto_enable_custom_integrations(
    hass: HomeAssistant, enable_custom_integrations: None
) -> None:
    """Enable custom integrations and initialize core exposed_entities."""
    assert await async_setup_component(hass, "homeassistant", {})
    await hass.async_block_till_done()


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return a mock Antigravity Assist config entry with a default profile subentry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=DEFAULT_PROFILE_NAME,
        unique_id=TEST_BRIDGE_URL.lower(),
        data={
            CONF_BRIDGE_URL: TEST_BRIDGE_URL,
            CONF_API_TOKEN: TEST_API_TOKEN,
        },
        subentries_data=[
            {
                "subentry_type": SUBENTRY_TYPE_PROFILE,
                "title": DEFAULT_PROFILE_NAME,
                "unique_id": "default",
                "data": {
                    CONF_BACKEND: "auto",
                    CONF_MODEL: "flash",
                    CONF_TIMEOUT: 60,
                    CONF_REUSE_CONVERSATION: False,
                },
            }
        ],
        entry_id="test_agy_assist_entry",
    )
