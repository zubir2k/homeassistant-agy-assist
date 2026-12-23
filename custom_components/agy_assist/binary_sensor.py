"""Binary sensor platform for Antigravity Desktop Assist."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import AgyAssistConfigEntry
from .const import DOMAIN, SUBENTRY_TYPE_PROFILE
from .coordinator import AgyAssistCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: AgyAssistConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up binary sensor entities."""
    coordinator = config_entry.runtime_data
    profile_subentries = [
        sub
        for sub in config_entry.subentries.values()
        if sub.subentry_type == SUBENTRY_TYPE_PROFILE
    ]

    if not profile_subentries:
        async_add_entities([AgyBridgeConnectedBinarySensor(coordinator, None)])
        return

    first = profile_subentries[0]
    async_add_entities(
        [AgyBridgeConnectedBinarySensor(coordinator, first)],
        config_subentry_id=first.subentry_id,
    )


class AgyBridgeConnectedBinarySensor(
    CoordinatorEntity[AgyAssistCoordinator], BinarySensorEntity
):
    """Indicates whether the Antigravity Desktop bridge and app are connected."""

    _attr_has_entity_name = True
    _attr_name = "Antigravity connected"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: AgyAssistCoordinator,
        subentry: ConfigSubentry | None,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        if subentry is not None:
            self._attr_unique_id = f"{entry.entry_id}_{subentry.subentry_id}_connected"
            device_name = subentry.title
            identifier = f"{entry.entry_id}_{subentry.subentry_id}"
        else:
            self._attr_unique_id = f"{entry.entry_id}_connected"
            device_name = entry.title
            identifier = entry.entry_id

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, identifier)},
            name=device_name,
            manufacturer="Google Antigravity",
            model="Assist Bridge",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def is_on(self) -> bool:
        """Return true if the bridge is reachable and Antigravity is running."""
        if self.coordinator.data is None:
            return False
        return self.coordinator.data.antigravity_running

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return bridge reachability metadata."""
        if self.coordinator.data is None:
            return {"bridge_reachable": False}
        return {
            "bridge_reachable": self.coordinator.data.reachable,
            "default_model": self.coordinator.data.default_model,
        }
