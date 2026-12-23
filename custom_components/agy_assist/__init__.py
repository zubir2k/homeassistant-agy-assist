"""The Antigravity Desktop Assist integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import AgyAssistCoordinator

PLATFORMS: list[Platform] = [
    Platform.AI_TASK,
    Platform.BINARY_SENSOR,
    Platform.CONVERSATION,
    Platform.SENSOR,
]

type AgyAssistConfigEntry = ConfigEntry[AgyAssistCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: AgyAssistConfigEntry) -> bool:
    """Set up Antigravity Desktop Assist from a config entry."""
    coordinator = AgyAssistCoordinator(hass, entry)
    await coordinator.async_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(
    hass: HomeAssistant, entry: AgyAssistConfigEntry
) -> None:
    """Reload integration when options or subentries change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: AgyAssistConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
