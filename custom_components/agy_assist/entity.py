"""Shared entity helpers for Antigravity Assist."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo

from .const import DOMAIN


def build_device_info(
    entry: ConfigEntry, subentry: ConfigSubentry | None
) -> DeviceInfo:
    """Build consistent DeviceInfo for a bridge or model profile subentry."""
    if subentry is not None:
        identifier = f"{entry.entry_id}_{subentry.subentry_id}"
        device_name = subentry.title
    else:
        identifier = entry.entry_id
        device_name = entry.title

    return DeviceInfo(
        identifiers={(DOMAIN, identifier)},
        name=device_name,
        manufacturer="Google Antigravity",
        model="Assist Bridge",
        entry_type=DeviceEntryType.SERVICE,
    )
