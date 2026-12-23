"""Coordinator and shared bridge client for Antigravity Desktop Assist."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
import logging
import time
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import CONF_API_TOKEN, CONF_BRIDGE_URL, DOMAIN

_LOGGER = logging.getLogger(__name__)

HEALTH_SCAN_INTERVAL = timedelta(seconds=30)


@dataclass
class ProfileStats:
    """Usage telemetry for a single model profile subentry."""

    requests_total: int = 0
    errors_total: int = 0
    last_latency_ms: int | None = None


@dataclass
class AgyBridgeHealth:
    """Health and usage telemetry for the Antigravity bridge."""

    reachable: bool
    antigravity_running: bool
    default_model: str | None
    profile_stats: dict[str, ProfileStats] = field(default_factory=dict)


class AgyAssistBridgeError(Exception):
    """Raised when the bridge returns an error or cannot be reached."""


class AgyAssistCoordinator(DataUpdateCoordinator[AgyBridgeHealth]):
    """Polls bridge health and tracks per-profile request telemetry."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=HEALTH_SCAN_INTERVAL,
        )
        self.profile_stats: dict[str, ProfileStats] = {}
        self._was_reachable: bool | None = None

    def get_stats(self, profile_id: str) -> ProfileStats:
        """Return or initialize stats for a profile."""
        if profile_id not in self.profile_stats:
            self.profile_stats[profile_id] = ProfileStats()
        return self.profile_stats[profile_id]

    @property
    def bridge_url(self) -> str:
        """Return normalized bridge URL."""
        return str(self.config_entry.data[CONF_BRIDGE_URL]).rstrip("/")

    @property
    def api_token(self) -> str:
        """Return configured Bearer token."""
        return str(self.config_entry.data[CONF_API_TOKEN])

    async def _async_update_data(self) -> AgyBridgeHealth:
        """Poll /health on the PC bridge."""
        session = async_get_clientsession(self.hass)
        try:
            async with session.get(
                f"{self.bridge_url}/health",
                timeout=aiohttp.ClientTimeout(total=5),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json(content_type=None)
                    if isinstance(data, dict):
                        if self._was_reachable is False:
                            _LOGGER.info(
                                "Antigravity bridge is reachable again (%s)",
                                self.bridge_url,
                            )
                        self._was_reachable = True
                        return AgyBridgeHealth(
                            reachable=True,
                            antigravity_running=bool(
                                data.get("antigravity_running", False)
                            ),
                            default_model=data.get("default_model"),
                            profile_stats=dict(self.profile_stats),
                        )
        except (aiohttp.ClientError, TimeoutError, ValueError):
            pass

        if self._was_reachable is not False:
            _LOGGER.warning(
                "Antigravity bridge is currently unreachable (%s)",
                self.bridge_url,
            )
        self._was_reachable = False

        return AgyBridgeHealth(
            reachable=False,
            antigravity_running=False,
            default_model=None,
            profile_stats=dict(self.profile_stats),
        )

    async def async_call_assist(
        self,
        payload: dict[str, Any],
        timeout_seconds: int,
        profile_id: str = "default",
    ) -> dict[str, Any]:
        """Send a prompt to /v1/assist and update telemetry."""
        return await self._async_post_json(
            "/v1/assist", payload, timeout_seconds, profile_id
        )

    async def async_generate_image(
        self,
        payload: dict[str, Any],
        timeout_seconds: int,
        profile_id: str = "default",
    ) -> dict[str, Any]:
        """Send an image generation request to /v1/generate-image."""
        return await self._async_post_json(
            "/v1/generate-image", payload, timeout_seconds, profile_id
        )

    async def _async_post_json(
        self,
        endpoint: str,
        payload: dict[str, Any],
        timeout_seconds: int,
        profile_id: str = "default",
    ) -> dict[str, Any]:
        """Post JSON to the bridge and update per-profile telemetry."""
        session = async_get_clientsession(self.hass)
        headers = {"Authorization": f"Bearer {self.api_token}"}
        stats = self.get_stats(profile_id)
        start = time.monotonic()
        stats.requests_total += 1

        try:
            async with session.post(
                f"{self.bridge_url}{endpoint}",
                json=payload,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=timeout_seconds + 15),
            ) as resp:
                if resp.status in (401, 403):
                    stats.errors_total += 1
                    self._push_stats()
                    self.config_entry.async_start_reauth(self.hass)
                    raise AgyAssistBridgeError(
                        "Invalid Bearer token. Please re-authenticate Antigravity Assist."
                    )

                try:
                    data = await resp.json(content_type=None)
                except (ValueError, aiohttp.ContentTypeError) as err:
                    stats.errors_total += 1
                    self._push_stats()
                    raise AgyAssistBridgeError(
                        f"Antigravity bridge returned an invalid response (HTTP {resp.status})."
                    ) from err

                if resp.status != 200:
                    stats.errors_total += 1
                    self._push_stats()
                    error_msg = (
                        data.get("error")
                        if isinstance(data, dict) and data.get("error")
                        else f"HTTP {resp.status}"
                    )
                    raise AgyAssistBridgeError(
                        f"Antigravity could not process the request: {error_msg}"
                    )

                if not isinstance(data, dict):
                    stats.errors_total += 1
                    self._push_stats()
                    raise AgyAssistBridgeError(
                        f"Antigravity bridge returned an unexpected payload (HTTP {resp.status})."
                    )

                stats.last_latency_ms = int((time.monotonic() - start) * 1000)
                self._push_stats()
                return data
        except AgyAssistBridgeError:
            raise
        except TimeoutError as err:
            stats.errors_total += 1
            self._push_stats()
            raise AgyAssistBridgeError(
                "Antigravity took too long to respond."
            ) from err
        except aiohttp.ClientError as err:
            stats.errors_total += 1
            self._push_stats()
            raise AgyAssistBridgeError(
                "Antigravity is currently unreachable."
            ) from err

    def _push_stats(self) -> None:
        """Update coordinator data in-place so sensors refresh immediately."""
        current = self.data
        if current is None:
            return
        self.async_set_updated_data(
            AgyBridgeHealth(
                reachable=current.reachable,
                antigravity_running=current.antigravity_running,
                default_model=current.default_model,
                profile_stats=dict(self.profile_stats),
            )
        )
