"""Diagnostic and quota sensor platform for Antigravity Assist."""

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
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import AgyAssistConfigEntry
from .const import SUBENTRY_TYPE_PROFILE
from .coordinator import AgyAssistCoordinator, ProfileStats
from .entity import build_device_info

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class AgySensorDescription(SensorEntityDescription):
    """Describes an Antigravity bridge diagnostic sensor."""

    value_fn: Callable[[ProfileStats], int | None]


@dataclass(frozen=True, kw_only=True)
class AgyQuotaSensorDescription(SensorEntityDescription):
    """Describes an Antigravity account quota sensor."""

    bucket_id: str


SENSORS: tuple[AgySensorDescription, ...] = (
    AgySensorDescription(
        key="requests_total",
        translation_key="requests_total",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda stats: stats.requests_total,
    ),
    AgySensorDescription(
        key="errors_total",
        translation_key="errors_total",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda stats: stats.errors_total,
    ),
    AgySensorDescription(
        key="last_latency_ms",
        translation_key="last_latency_ms",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MILLISECONDS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda stats: stats.last_latency_ms,
    ),
)

QUOTA_SENSORS: tuple[AgyQuotaSensorDescription, ...] = (
    AgyQuotaSensorDescription(
        key="gemini_5h_remaining",
        translation_key="gemini_5h_remaining",
        bucket_id="gemini-5h",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:gauge",
    ),
    AgyQuotaSensorDescription(
        key="gemini_weekly_remaining",
        translation_key="gemini_weekly_remaining",
        bucket_id="gemini-weekly",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:calendar-week",
    ),
    AgyQuotaSensorDescription(
        key="claude_gpt_5h_remaining",
        translation_key="claude_gpt_5h_remaining",
        bucket_id="3p-5h",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:gauge",
    ),
    AgyQuotaSensorDescription(
        key="claude_gpt_weekly_remaining",
        translation_key="claude_gpt_weekly_remaining",
        bucket_id="3p-weekly",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:calendar-week",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: AgyAssistConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up diagnostic and quota sensor entities."""
    coordinator = config_entry.runtime_data
    profile_subentries = [
        sub
        for sub in config_entry.subentries.values()
        if sub.subentry_type == SUBENTRY_TYPE_PROFILE
    ]

    if not profile_subentries:
        entities: list[SensorEntity] = [
            AgyDiagnosticSensor(coordinator, description, None)
            for description in SENSORS
        ]
        entities.extend(
            AgyQuotaSensor(coordinator, description, None)
            for description in QUOTA_SENSORS
        )
        async_add_entities(entities)
        return

    for idx, subentry in enumerate(profile_subentries):
        sub_entities: list[SensorEntity] = [
            AgyDiagnosticSensor(coordinator, description, subentry)
            for description in SENSORS
        ]
        if idx == 0:
            sub_entities.extend(
                AgyQuotaSensor(coordinator, description, subentry)
                for description in QUOTA_SENSORS
            )
        async_add_entities(
            sub_entities,
            config_subentry_id=subentry.subentry_id,
        )


class AgyDiagnosticSensor(CoordinatorEntity[AgyAssistCoordinator], SensorEntity):
    """Diagnostic sensor for Antigravity Assist."""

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
        else:
            self._attr_unique_id = f"{entry.entry_id}_{description.key}"

        self._attr_device_info = build_device_info(entry, subentry)

    @property
    def native_value(self) -> int | None:
        """Return the sensor value."""
        if self.coordinator.data is None:
            return None
        stats = self.coordinator.data.profile_stats.get(self._profile_id)
        if stats is None:
            return self.entity_description.value_fn(ProfileStats())
        return self.entity_description.value_fn(stats)


class AgyQuotaSensor(CoordinatorEntity[AgyAssistCoordinator], SensorEntity):
    """Account quota remaining sensor for Antigravity."""

    entity_description: AgyQuotaSensorDescription
    _attr_has_entity_name = True
    _unrecorded_attributes = frozenset({"reset_time", "description"})

    def __init__(
        self,
        coordinator: AgyAssistCoordinator,
        description: AgyQuotaSensorDescription,
        subentry: ConfigSubentry | None,
    ) -> None:
        """Initialize the quota sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        entry = coordinator.config_entry

        if subentry is not None:
            self._attr_unique_id = (
                f"{entry.entry_id}_{subentry.subentry_id}_{description.key}"
            )
        else:
            self._attr_unique_id = f"{entry.entry_id}_{description.key}"

        self._attr_device_info = build_device_info(entry, subentry)

    @property
    def native_value(self) -> float | None:
        """Return remaining quota percentage."""
        if self.coordinator.data is None:
            return None
        bucket = self.coordinator.data.usage_buckets.get(
            self.entity_description.bucket_id
        )
        if not isinstance(bucket, dict):
            return None
        val = bucket.get("remaining_percent")
        return float(val) if val is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, object] | None:
        """Return reset timestamp and description."""
        if self.coordinator.data is None:
            return None
        bucket = self.coordinator.data.usage_buckets.get(
            self.entity_description.bucket_id
        )
        if not isinstance(bucket, dict):
            return None
        attrs: dict[str, object] = {}
        if bucket.get("reset_time"):
            attrs["reset_time"] = bucket["reset_time"]
        if bucket.get("description"):
            attrs["description"] = bucket["description"]
        return attrs or None
