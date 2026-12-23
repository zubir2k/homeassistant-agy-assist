"""Config flow for Antigravity Assist."""

from __future__ import annotations

import logging
from typing import Any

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
    CONF_API_TOKEN,
    CONF_BACKEND,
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


async def _validate_bridge(
    hass_session: aiohttp.ClientSession,
    bridge_url: str,
    api_token: str,
) -> dict[str, Any]:
    """Validate connectivity and authentication against the bridge."""
    url = f"{bridge_url.rstrip('/')}/v1/ping"
    headers = {"Authorization": f"Bearer {api_token}"}
    try:
        async with hass_session.get(
            url,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=10),
        ) as resp:
            if resp.status in (401, 403):
                raise InvalidAuthError
            if resp.status != 200:
                raise CannotConnectError
            try:
                data = await resp.json(content_type=None)
            except (ValueError, aiohttp.ContentTypeError) as err:
                raise CannotConnectError from err
            if not isinstance(data, dict):
                raise CannotConnectError
            return data
    except (aiohttp.ClientError, TimeoutError) as err:
        raise CannotConnectError from err


async def _fetch_bridge_models(
    hass_session: aiohttp.ClientSession,
    bridge_url: str,
    api_token: str,
) -> list[str]:
    """Fetch available models from /v1/models on the bridge."""
    url = f"{bridge_url.rstrip('/')}/v1/models"
    headers = {"Authorization": f"Bearer {api_token}"}
    try:
        async with hass_session.get(
            url,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=10),
        ) as resp:
            if resp.status == 200:
                data = await resp.json(content_type=None)
                if isinstance(data, dict):
                    models = data.get("models")
                    if isinstance(models, list) and models:
                        return [str(m) for m in models]
    except (aiohttp.ClientError, TimeoutError, ValueError):
        pass
    return list(MODELS)


def _model_options(
    models: list[str], current: str | None = None
) -> list[SelectOptionDict]:
    """Build SelectOptionDict list preserving any currently configured model."""
    ordered = list(models) if models else list(MODELS)
    if "default" not in ordered:
        ordered.insert(0, "default")
    if current and current not in ordered:
        ordered.append(current)
    return [
        SelectOptionDict(value=m, label=_MODEL_LABELS.get(m, m)) for m in ordered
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
        self._models: list[str] = list(MODELS)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Step 1: Connect to the bridge and discover available models."""
        errors: dict[str, str] = {}

        if user_input is not None:
            bridge_url = user_input[CONF_BRIDGE_URL].strip().rstrip("/")
            api_token = user_input[CONF_API_TOKEN].strip()

            await self.async_set_unique_id(bridge_url.lower())
            self._abort_if_unique_id_configured()

            session = async_get_clientsession(self.hass)
            try:
                ping_data = await _validate_bridge(session, bridge_url, api_token)
            except CannotConnectError:
                errors["base"] = "cannot_connect"
            except InvalidAuthError:
                errors["base"] = "invalid_auth"
            except Exception:
                _LOGGER.exception("Unexpected error validating Antigravity bridge")
                errors["base"] = "unknown"
            else:
                self._bridge_url = bridge_url
                self._api_token = api_token
                discovered = ping_data.get("models")
                if isinstance(discovered, list) and discovered:
                    self._models = [str(m) for m in discovered]
                else:
                    self._models = await _fetch_bridge_models(
                        session, bridge_url, api_token
                    )
                return await self.async_step_profile()

        schema = vol.Schema(
            {
                vol.Required(CONF_BRIDGE_URL, default=DEFAULT_BRIDGE_URL): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.URL)
                ),
                vol.Required(CONF_API_TOKEN): TextSelector(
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
            return self.async_create_entry(
                title=DEFAULT_PROFILE_NAME,
                data={
                    CONF_BRIDGE_URL: self._bridge_url,
                    CONF_API_TOKEN: self._api_token,
                },
                subentries=[
                    {
                        "subentry_type": SUBENTRY_TYPE_PROFILE,
                        "title": DEFAULT_PROFILE_NAME,
                        "unique_id": "default",
                        "data": {
                            CONF_BACKEND: user_input[CONF_BACKEND],
                            CONF_MODEL: user_input[CONF_MODEL],
                            CONF_TIMEOUT: int(user_input[CONF_TIMEOUT]),
                            CONF_REUSE_CONVERSATION: user_input[
                                CONF_REUSE_CONVERSATION
                            ],
                        },
                    }
                ],
            )

        return self.async_show_form(
            step_id="profile",
            data_schema=_profile_schema(self._models),
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow updating the bridge URL and Bearer token from the UI."""
        errors: dict[str, str] = {}
        reconfigure_entry = self._get_reconfigure_entry()

        if user_input is not None:
            bridge_url = user_input[CONF_BRIDGE_URL].strip().rstrip("/")
            new_token = str(user_input.get(CONF_API_TOKEN) or "").strip()
            api_token = new_token or str(reconfigure_entry.data[CONF_API_TOKEN])
            new_uid = bridge_url.lower()

            if new_uid != (reconfigure_entry.unique_id or "").lower():
                await self.async_set_unique_id(new_uid)
                self._abort_if_unique_id_configured()

            session = async_get_clientsession(self.hass)
            try:
                await _validate_bridge(session, bridge_url, api_token)
            except CannotConnectError:
                errors["base"] = "cannot_connect"
            except InvalidAuthError:
                errors["base"] = "invalid_auth"
            except Exception:
                _LOGGER.exception("Unexpected error during reconfigure")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    reconfigure_entry,
                    unique_id=new_uid,
                    data_updates={
                        CONF_BRIDGE_URL: bridge_url,
                        CONF_API_TOKEN: api_token,
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_BRIDGE_URL,
                    default=reconfigure_entry.data.get(
                        CONF_BRIDGE_URL, DEFAULT_BRIDGE_URL
                    ),
                ): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
                vol.Optional(CONF_API_TOKEN): TextSelector(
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
            api_token = user_input[CONF_API_TOKEN].strip()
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
                vol.Required(CONF_API_TOKEN): TextSelector(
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
            entry.data[CONF_API_TOKEN],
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
