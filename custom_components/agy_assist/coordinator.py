"""Coordinator and shared bridge client for Antigravity Assist."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
import logging
import time
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    BRIDGE_TYPE_AGY_API,
    BRIDGE_TYPE_AGY_BRIDGE,
    CONF_API_TOKEN,
    CONF_BRIDGE_TYPE,
    CONF_BRIDGE_URL,
    DOMAIN,
)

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
    usage_buckets: dict[str, dict[str, Any]] = field(default_factory=dict)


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
        self._ha_app_sessions: dict[str, str] = {}
        self._usage_buckets: dict[str, dict[str, Any]] = {}
        self._last_usage_fetch: float = 0.0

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
        """Return configured Bearer token (may be empty for ha-antigravity-app)."""
        return str(self.config_entry.data.get(CONF_API_TOKEN) or "").strip()

    @property
    def bridge_type(self) -> str:
        """Return detected bridge type."""
        return str(
            self.config_entry.data.get(CONF_BRIDGE_TYPE, BRIDGE_TYPE_AGY_BRIDGE)
        )

    def _auth_headers(self) -> dict[str, str]:
        """Return Authorization header only when a token is configured."""
        if self.api_token:
            return {"Authorization": f"Bearer {self.api_token}"}
        return {}

    async def _async_refresh_usage(self, session: aiohttp.ClientSession) -> None:
        """Fetch account quota usage every 5 minutes without failing health."""
        now = time.monotonic()
        if self._usage_buckets and (now - self._last_usage_fetch) < 300:
            return
        self._last_usage_fetch = now
        endpoint = (
            "/api/usage"
            if self.bridge_type == BRIDGE_TYPE_AGY_API
            else "/v1/usage"
        )
        try:
            async with session.get(
                f"{self.bridge_url}{endpoint}",
                headers=self._auth_headers(),
                timeout=aiohttp.ClientTimeout(total=5),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json(content_type=None)
                    buckets = data.get("buckets")
                    if isinstance(buckets, dict):
                        self._usage_buckets = buckets
        except (aiohttp.ClientError, TimeoutError, ValueError, AssertionError):
            pass

    async def _async_update_data(self) -> AgyBridgeHealth:
        """Poll /health on agy-bridge or ha-antigravity-app."""
        session = async_get_clientsession(self.hass)
        try:
            async with session.get(
                f"{self.bridge_url}/health",
                timeout=aiohttp.ClientTimeout(total=5),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json(content_type=None)
                    if data.get("service") == "agy-api":
                        running = bool(data.get("authenticated", True))
                    else:
                        running = bool(data.get("antigravity_running", False))
                    await self._async_refresh_usage(session)
                    return AgyBridgeHealth(
                        reachable=True,
                        antigravity_running=running,
                        default_model=data.get("default_model"),
                        profile_stats=dict(self.profile_stats),
                        usage_buckets=dict(self._usage_buckets),
                    )
        except (aiohttp.ClientError, TimeoutError):
            pass

        return AgyBridgeHealth(
            reachable=False,
            antigravity_running=False,
            default_model=None,
            profile_stats=dict(self.profile_stats),
            usage_buckets=dict(self._usage_buckets),
        )

    async def async_call_assist(
        self,
        payload: dict[str, Any],
        timeout_seconds: int,
        profile_id: str = "default",
    ) -> dict[str, Any]:
        """Send a prompt to /v1/assist (or /api/generate for agy-api)."""
        if self.bridge_type == BRIDGE_TYPE_AGY_API:
            return await self._async_call_agy_api(payload, timeout_seconds, profile_id)
        return await self._async_post_json(
            "/v1/assist", payload, timeout_seconds, profile_id
        )

    async def _async_call_agy_api(
        self,
        payload: dict[str, Any],
        timeout_seconds: int,
        profile_id: str,
    ) -> dict[str, Any]:
        """Translate request to compatible /api/generate endpoint."""
        meta = []
        if payload.get("language"):
            meta.append(f"language={payload['language']}")
        if payload.get("area_name"):
            meta.append(f"area={payload['area_name']}")
        header = f"[Home Assistant Assist ({', '.join(meta)})]" if meta else "[Home Assistant Assist]"
        prompt = (
            f"{header}\n"
            "Reply concisely in plain spoken-friendly text unless detailed formatting is requested.\n\n"
            f"User: {payload['text']}"
        )

        body: dict[str, Any] = {
            "prompt": prompt,
            "timeout": timeout_seconds,
        }
        model = str(payload.get("model") or "").strip()
        if model and model not in ("default", "flash_lite", "flash", "pro"):
            body["model"] = model
        if payload.get("reuse_conversation") and profile_id in self._ha_app_sessions:
            body["conversation_id"] = self._ha_app_sessions[profile_id]

        data = await self._async_post_json(
            "/api/generate", body, timeout_seconds, profile_id
        )
        conv_id = data.get("conversation_id")
        if payload.get("reuse_conversation") and conv_id:
            self._ha_app_sessions[profile_id] = str(conv_id)

        return {
            "reply": str(data.get("response") or data.get("reply") or "").strip(),
            "agy_conversation_id": conv_id,
        }

    async def async_generate_image(
        self,
        payload: dict[str, Any],
        timeout_seconds: int,
        profile_id: str = "default",
    ) -> dict[str, Any]:
        """Send an image generation request to /v1/generate-image."""
        if self.bridge_type == BRIDGE_TYPE_AGY_API:
            raise AgyAssistBridgeError(
                "Image generation requires agy-bridge (not supported by /api/generate)."
            )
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
        headers = self._auth_headers()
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
                if resp.status == 401:
                    stats.errors_total += 1
                    self._push_stats()
                    self.config_entry.async_start_reauth(self.hass)
                    raise AgyAssistBridgeError("Invalid Bearer token")

                data = await resp.json(content_type=None)
                if resp.status != 200:
                    stats.errors_total += 1
                    self._push_stats()
                    error_msg = (
                        data.get("error") or data.get("message")
                        if isinstance(data, dict)
                        else f"HTTP {resp.status}"
                    )
                    raise AgyAssistBridgeError(
                        f"Antigravity could not process the request: {error_msg}"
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
                usage_buckets=dict(self._usage_buckets),
            )
        )
