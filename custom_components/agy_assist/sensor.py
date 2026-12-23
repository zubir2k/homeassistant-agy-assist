"""Diagnostic sensor platform for Antigravity Desktop Assist."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import AgyAssistConfigEntry
from .const import DOMAIN, SUBENTRY_TYPE_PROFILE
from .coordinator import AgyAssistCoordinator, ProfileStats


@dataclass(frozen=True, kw_only=True)
class AgySensorDescription(SensorEntityDescription):
    """Describes an Antigravity bridge diagnostic sensor."""

    value_fn: Callable[[ProfileStats], int | None]


SENSORS: tuple[AgySensorDescription, ...] = (
    AgySensorDescription(
        key="requests_total",
        name="Requests",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda stats: stats.requests_total,
    ),
    AgySensorDescription(
        key="errors_total",
        name="Errors",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda stats: stats.errors_total,
    ),
    AgySensorDescription(
        key="last_latency_ms",
        name="Last response time",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MILLISECONDS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda stats: stats.last_latency_ms,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: AgyAssistConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up diagnostic sensor entities."""
    coordinator = config_entry.runtime_data
    profile_subentries = [
        sub
        for sub in config_entry.subentries.values()
        if sub.subentry_type == SUBENTRY_TYPE_PROFILE
    ]

    if not profile_subentries:
        async_add_entities(
            AgyDiagnosticSensor(coordinator, description, None)
            for description in SENSORS
        )
        return

    for subentry in profile_subentries:
        async_add_entities(
            [
                AgyDiagnosticSensor(coordinator, description, subentry)
                for description in SENSORS
            ],
            config_subentry_id=subentry.subentry_id,
        )


class AgyDiagnosticSensor(CoordinatorEntity[AgyAssistCoordinator], SensorEntity):
    """Diagnostic sensor for Antigravity Desktop Assist."""

    entity_description: AgySensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: AgyAssistCoordinator,
        description: AgySensorDescription,
        subentry: ConfigSubentry | None,
    ) -> None:
        """Initialize the diagnostic sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._profile_id = subentry.subentry_id if subentry is not None else "default"
        entry = coordinator.config_entry

        if subentry is not None:
            self._attr_unique_id = (
                f"{entry.entry_id}_{subentry.subentry_id}_{description.key}"
            )
            device_name = subentry.title
            identifier = f"{entry.entry_id}_{subentry.subentry_id}"
        else:
            self._attr_unique_id = f"{entry.entry_id}_{description.key}"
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
    def native_value(self) -> int | None:
        """Return the sensor value."""
        if self.coordinator.data is None:
            return None
        stats = self.coordinator.data.profile_stats.get(self._profile_id)
        if stats is None:
            return self.entity_description.value_fn(ProfileStats())
        return self.entity_description.value_fn(stats)
