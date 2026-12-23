"""Diagnostics support for Antigravity Assist (secrets redacted)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import AgyAssistConfigEntry
from .const import CONF_API_TOKEN, CONF_BRIDGE_URL

TO_REDACT = {
    CONF_API_TOKEN,
    CONF_BRIDGE_URL,
    "api_token",
    "bridge_url",
    "token",
    "authorization",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: AgyAssistConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for an Antigravity Assist config entry."""
    coordinator = entry.runtime_data
    health = coordinator.data
    return {
        "entry": async_redact_data(
            {
                "entry_id": entry.entry_id,
                "title": entry.title,
                "data": dict(entry.data),
                "options": dict(entry.options),
                "subentries": [
                    {
                        "subentry_type": sub.subentry_type,
                        "title": sub.title,
                        "data": dict(sub.data),
                    }
                    for sub in entry.subentries.values()
                ],
            },
            TO_REDACT,
        ),
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "health": asdict(health) if health is not None else None,
        },
    }
