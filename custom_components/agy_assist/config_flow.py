"""Config flow for Antigravity Assist."""

from __future__ import annotations

import asyncio
import logging
from typing import Any
from urllib.parse import urlparse

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    BACKENDS,
    BRIDGE_TYPE_AGY_API,
    BRIDGE_TYPE_AGY_BRIDGE,
    CONF_API_TOKEN,
    CONF_BACKEND,
    CONF_BRIDGE_TYPE,
    CONF_BRIDGE_URL,
    CONF_MODEL,
    CONF_PROFILE_NAME,
    CONF_REUSE_CONVERSATION,
    CONF_TIMEOUT,
    DEFAULT_BACKEND,
    DEFAULT_BRIDGE_URL,
    DEFAULT_MODEL,
    DEFAULT_PROFILE_NAME,
    DEFAULT_REUSE_CONVERSATION,
    DEFAULT_TIMEOUT,
    DOMAIN,
    MODELS,
    SUBENTRY_TYPE_PROFILE,
)

_LOGGER = logging.getLogger(__name__)

_DISCOVERY_URLS = (
    "http://68eea963-antigravity:8120",
    "http://local-agy-bridge:8766",
    "http://homeassistant.local:8120",
    "http://homeassistant.local:8766",
    "http://127.0.0.1:8120",
    "http://127.0.0.1:8766",
)

_MODEL_LABELS = {
    "default": "Default (Antigravity configured)",
    "flash_lite": "Desktop: Flash Lite",
    "flash": "Desktop: Flash",
    "pro": "Desktop: Pro",
}


class CannotConnectError(Exception):
    """Error to indicate we cannot connect to the bridge."""


class InvalidAuthError(Exception):
    """Error to indicate invalid bearer token."""


async def _probe_health(
    hass_session: aiohttp.ClientSession, base_url: str
) -> str | None:
    """Return base_url if a compatible /health endpoint responds."""
    try:
        async with hass_session.get(
            f"{base_url}/health",
            timeout=aiohttp.ClientTimeout(total=1.2),
        ) as resp:
            if resp.status == 200:
                data = await resp.json(content_type=None)
                if isinstance(data, dict) and (
                    data.get("ok") is True or data.get("service") == "agy-api"
                ):
                    return base_url
    except (aiohttp.ClientError, TimeoutError, AssertionError, ValueError):
        pass
    return None


async def _discover_default_url(hass_session: aiohttp.ClientSession) -> str:
    """Auto-discover local HAOS add-ons (:8120 or :8766) if running."""
    results = await asyncio.gather(
        *(_probe_health(hass_session, url) for url in _DISCOVERY_URLS)
    )
    for found in results:
        if found:
            return found
    return DEFAULT_BRIDGE_URL


def _candidate_urls(raw_url: str) -> list[str]:
    """Expand host-only URLs to try both :8766 (agy-bridge) and :8120 (agy-api)."""
    clean = raw_url.strip().rstrip("/")
    parsed = urlparse(clean)
    if parsed.port is None and parsed.scheme in ("http", "https") and parsed.netloc:
        return [f"{clean}:8766", f"{clean}:8120"]
    return [clean]


async def _validate_single_url(
    hass_session: aiohttp.ClientSession,
    bridge_url: str,
    api_token: str,
) -> dict[str, Any]:
    """Validate one URL against /v1/ping (agy-bridge) or /health (agy-api)."""
    headers = {"Authorization": f"Bearer {api_token}"} if api_token else {}
    try:
        async with hass_session.get(
            f"{bridge_url}/v1/ping",
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=6),
        ) as resp:
            if resp.status in (401, 403):
                raise InvalidAuthError
            if resp.status == 200:
                data = await resp.json()
                return {
                    "bridge_type": BRIDGE_TYPE_AGY_BRIDGE,
                    "bridge_url": bridge_url,
                    "models": data.get("models") or list(MODELS),
                }
    except InvalidAuthError:
        raise
    except (aiohttp.ClientError, TimeoutError, ValueError, AssertionError) as err:
        raise CannotConnectError from err

    # Fallback: check morhimi/ha-antigravity-app (/health with service == "agy-api")
    try:
        async with hass_session.get(
            f"{bridge_url}/health",
            timeout=aiohttp.ClientTimeout(total=6),
        ) as resp:
            if resp.status == 200:
                data = await resp.json(content_type=None)
                if isinstance(data, dict) and data.get("service") == "agy-api":
                    models = ["default"]
                    default_model = data.get("default_model")
                    if default_model and str(default_model) not in models:
                        models.append(str(default_model))
                    return {
                        "bridge_type": BRIDGE_TYPE_AGY_API,
                        "bridge_url": bridge_url,
                        "models": models,
                    }
    except (aiohttp.ClientError, TimeoutError) as err:
        raise CannotConnectError from err

    raise CannotConnectError


async def _validate_bridge(
    hass_session: aiohttp.ClientSession,
    raw_url: str,
    api_token: str,
) -> dict[str, Any]:
    """Validate connectivity and auto-detect agy-bridge (:8766) vs agy-api (:8120)."""
    last_err: Exception = CannotConnectError()
    for url in _candidate_urls(raw_url):
        try:
            return await _validate_single_url(hass_session, url, api_token)
        except InvalidAuthError:
            raise
        except CannotConnectError as err:
            last_err = err
    raise last_err


async def _fetch_bridge_models(
    hass_session: aiohttp.ClientSession,
    bridge_url: str,
    api_token: str,
    bridge_type: str = BRIDGE_TYPE_AGY_BRIDGE,
) -> list[str]:
    """Fetch available models from /v1/models (agy-bridge) or /health (agy-api)."""
    base = bridge_url.rstrip("/")
    headers = {"Authorization": f"Bearer {api_token}"} if api_token else {}
    if bridge_type == BRIDGE_TYPE_AGY_API:
        try:
            async with hass_session.get(
                f"{base}/health",
                timeout=aiohttp.ClientTimeout(total=6),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json(content_type=None)
                    models = ["default"]
                    dm = data.get("default_model")
                    if dm and str(dm) not in models:
                        models.append(str(dm))
                    return models
        except (aiohttp.ClientError, TimeoutError):
            pass
        return ["default"]

    try:
        async with hass_session.get(
            f"{base}/v1/models",
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=10),
        ) as resp:
            if resp.status == 200:
                data = await resp.json(content_type=None)
                models = data.get("models")
                if isinstance(models, list) and models:
                    return [str(m) for m in models]
    except (aiohttp.ClientError, TimeoutError):
        pass
    return list(MODELS)


def _model_options(models: list[str], current: str | None = None) -> list[SelectOptionDict]:
    """Build SelectOptionDict list preserving any currently configured model."""
    ordered = list(models) if models else list(MODELS)
    if "default" not in ordered:
        ordered.insert(0, "default")
    if current and current not in ordered:
        ordered.append(current)
    return [
        SelectOptionDict(value=m, label=_MODEL_LABELS.get(m, m))
        for m in ordered
    ]


def _profile_schema(
    models: list[str],
    defaults: dict[str, Any] | None = None,
    include_name: bool = False,
) -> vol.Schema:
    """Build schema for a profile subentry."""
    d = defaults or {}
    current_model = str(d.get(CONF_MODEL, DEFAULT_MODEL))
    fields: dict[Any, Any] = {}
    if include_name:
        fields[
            vol.Required(
                CONF_PROFILE_NAME,
                default=d.get(CONF_PROFILE_NAME, DEFAULT_PROFILE_NAME),
            )
        ] = TextSelector()
    fields.update(
        {
            vol.Required(
                CONF_BACKEND, default=d.get(CONF_BACKEND, DEFAULT_BACKEND)
            ): SelectSelector(
                SelectSelectorConfig(
                    options=BACKENDS,
                    mode=SelectSelectorMode.DROPDOWN,
                    translation_key="backend",
                )
            ),
            vol.Required(CONF_MODEL, default=current_model): SelectSelector(
                SelectSelectorConfig(
                    options=_model_options(models, current_model),
                    mode=SelectSelectorMode.DROPDOWN,
                    custom_value=True,
                )
            ),
            vol.Required(
                CONF_TIMEOUT, default=d.get(CONF_TIMEOUT, DEFAULT_TIMEOUT)
            ): NumberSelector(
                NumberSelectorConfig(
                    min=10,
                    max=300,
                    step=5,
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement="s",
                )
            ),
            vol.Required(
                CONF_REUSE_CONVERSATION,
                default=d.get(CONF_REUSE_CONVERSATION, DEFAULT_REUSE_CONVERSATION),
            ): BooleanSelector(),
        }
    )
    return vol.Schema(fields)


class AgyAssistConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Antigravity Assist."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize flow state."""
        self._bridge_url: str = DEFAULT_BRIDGE_URL
        self._api_token: str = ""
        self._bridge_type: str = BRIDGE_TYPE_AGY_BRIDGE
        self._models: list[str] = list(MODELS)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Step 1: Connect to agy-bridge (:8766) or ha-antigravity-app (:8120)."""
        errors: dict[str, str] = {}
        session = async_get_clientsession(self.hass)

        if user_input is not None:
            raw_url = user_input[CONF_BRIDGE_URL].strip().rstrip("/")
            api_token = str(user_input.get(CONF_API_TOKEN) or "").strip()

            try:
                info = await _validate_bridge(session, raw_url, api_token)
            except CannotConnectError:
                errors["base"] = "cannot_connect"
            except InvalidAuthError:
                errors["base"] = "invalid_auth"
            except Exception:
                _LOGGER.exception("Unexpected error validating Antigravity bridge")
                errors["base"] = "unknown"
            else:
                resolved_url = str(info["bridge_url"])
                await self.async_set_unique_id(resolved_url.lower())
                self._abort_if_unique_id_configured()

                self._bridge_url = resolved_url
                self._api_token = api_token
                self._bridge_type = str(info["bridge_type"])
                discovered = info.get("models")
                if isinstance(discovered, list) and discovered:
                    self._models = [str(m) for m in discovered]
                return await self.async_step_profile()

        suggested_url = (
            user_input[CONF_BRIDGE_URL]
            if user_input is not None
            else await _discover_default_url(session)
        )

        schema = vol.Schema(
            {
                vol.Required(CONF_BRIDGE_URL, default=suggested_url): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.URL)
                ),
                vol.Optional(CONF_API_TOKEN, default=""): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
            }
        )

        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_profile(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Step 2: Configure the default model profile using discovered models."""
        if user_input is not None:
            default_backend = (
                "cli"
                if self._bridge_type == BRIDGE_TYPE_AGY_API
                else user_input[CONF_BACKEND]
            )
            entry_data: dict[str, Any] = {
                CONF_BRIDGE_URL: self._bridge_url,
                CONF_API_TOKEN: self._api_token,
            }
            if self._bridge_type != BRIDGE_TYPE_AGY_BRIDGE:
                entry_data[CONF_BRIDGE_TYPE] = self._bridge_type
            return self.async_create_entry(
                title=DEFAULT_PROFILE_NAME,
                data=entry_data,
                subentries=[
                    {
                        "subentry_type": SUBENTRY_TYPE_PROFILE,
                        "title": DEFAULT_PROFILE_NAME,
                        "unique_id": "default",
                        "data": {
                            CONF_BACKEND: default_backend,
                            CONF_MODEL: user_input[CONF_MODEL],
                            CONF_TIMEOUT: int(user_input[CONF_TIMEOUT]),
                            CONF_REUSE_CONVERSATION: user_input[
                                CONF_REUSE_CONVERSATION
                            ],
                        },
                    }
                ],
            )

        defaults = (
            {CONF_BACKEND: "cli"}
            if self._bridge_type == BRIDGE_TYPE_AGY_API
            else None
        )
        return self.async_show_form(
            step_id="profile",
            data_schema=_profile_schema(self._models, defaults=defaults),
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow updating the bridge URL and Bearer token from the UI."""
        errors: dict[str, str] = {}
        reconfigure_entry = self._get_reconfigure_entry()

        if user_input is not None:
            raw_url = user_input[CONF_BRIDGE_URL].strip().rstrip("/")
            entered_token = str(user_input.get(CONF_API_TOKEN) or "").strip()
            api_token = entered_token or str(
                reconfigure_entry.data.get(CONF_API_TOKEN) or ""
            )
            session = async_get_clientsession(self.hass)
            try:
                info = await _validate_bridge(session, raw_url, api_token)
            except CannotConnectError:
                errors["base"] = "cannot_connect"
            except InvalidAuthError:
                errors["base"] = "invalid_auth"
            except Exception:
                _LOGGER.exception("Unexpected error during reconfigure")
                errors["base"] = "unknown"
            else:
                new_url = str(info["bridge_url"])
                new_uid = new_url.lower()
                if new_uid != (reconfigure_entry.unique_id or "").lower():
                    await self.async_set_unique_id(new_uid)
                    self._abort_if_unique_id_configured(
                        updates={
                            CONF_BRIDGE_URL: new_url,
                            CONF_API_TOKEN: api_token,
                        }
                    )
                updates: dict[str, Any] = {
                    CONF_BRIDGE_URL: new_url,
                    CONF_API_TOKEN: api_token,
                }
                if info["bridge_type"] != BRIDGE_TYPE_AGY_BRIDGE:
                    updates[CONF_BRIDGE_TYPE] = info["bridge_type"]
                return self.async_update_reload_and_abort(
                    reconfigure_entry,
                    unique_id=new_uid,
                    data_updates=updates,
                )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_BRIDGE_URL,
                    default=reconfigure_entry.data.get(
                        CONF_BRIDGE_URL, DEFAULT_BRIDGE_URL
                    ),
                ): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
                vol.Optional(CONF_API_TOKEN, default=""): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
            }
        )
        return self.async_show_form(
            step_id="reconfigure", data_schema=schema, errors=errors
        )

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> ConfigFlowResult:
        """Handle reauthentication when the bridge Bearer token is rotated."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm new Bearer token."""
        errors: dict[str, str] = {}
        reauth_entry = self._get_reauth_entry()

        if user_input is not None:
            api_token = str(user_input.get(CONF_API_TOKEN) or "").strip()
            bridge_url = reauth_entry.data[CONF_BRIDGE_URL]
            session = async_get_clientsession(self.hass)
            try:
                await _validate_bridge(session, bridge_url, api_token)
            except CannotConnectError:
                errors["base"] = "cannot_connect"
            except InvalidAuthError:
                errors["base"] = "invalid_auth"
            except Exception:
                _LOGGER.exception("Unexpected error during reauth")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    reauth_entry,
                    data_updates={CONF_API_TOKEN: api_token},
                )

        schema = vol.Schema(
            {
                vol.Optional(CONF_API_TOKEN, default=""): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
            }
        )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "bridge_url": reauth_entry.data[CONF_BRIDGE_URL],
            },
        )

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return supported subentry types."""
        return {SUBENTRY_TYPE_PROFILE: AgyAssistProfileSubentryFlow}


class AgyAssistProfileSubentryFlow(ConfigSubentryFlow):
    """Add or reconfigure a model profile subentry."""

    async def _get_models(self) -> list[str]:
        """Fetch live models from the parent bridge."""
        entry = self._get_entry()
        session = async_get_clientsession(self.hass)
        return await _fetch_bridge_models(
            session,
            entry.data[CONF_BRIDGE_URL],
            str(entry.data.get(CONF_API_TOKEN) or ""),
            str(entry.data.get(CONF_BRIDGE_TYPE, BRIDGE_TYPE_AGY_BRIDGE)),
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Add a new Antigravity profile subentry."""
        if user_input is not None:
            name = user_input[CONF_PROFILE_NAME].strip()
            return self.async_create_entry(
                title=name,
                data={
                    CONF_BACKEND: user_input[CONF_BACKEND],
                    CONF_MODEL: user_input[CONF_MODEL],
                    CONF_TIMEOUT: int(user_input[CONF_TIMEOUT]),
                    CONF_REUSE_CONVERSATION: user_input[CONF_REUSE_CONVERSATION],
                },
            )

        models = await self._get_models()
        return self.async_show_form(
            step_id="user",
            data_schema=_profile_schema(models, include_name=True),
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Reconfigure an existing profile subentry."""
        subentry = self._get_reconfigure_subentry()
        if user_input is not None:
            name = user_input[CONF_PROFILE_NAME].strip()
            return self.async_update_reload_and_abort(
                self._get_entry(),
                subentry,
                title=name,
                data={
                    CONF_BACKEND: user_input[CONF_BACKEND],
                    CONF_MODEL: user_input[CONF_MODEL],
                    CONF_TIMEOUT: int(user_input[CONF_TIMEOUT]),
                    CONF_REUSE_CONVERSATION: user_input[CONF_REUSE_CONVERSATION],
                },
            )

        models = await self._get_models()
        defaults = {
            CONF_PROFILE_NAME: subentry.title,
            **subentry.data,
        }
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_profile_schema(models, defaults=defaults, include_name=True),
        )
