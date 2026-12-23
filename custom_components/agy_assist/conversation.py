"""Conversation platform for Antigravity Desktop Assist."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Literal

from homeassistant.components import conversation
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import MATCH_ALL
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr, intent
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import AgyAssistConfigEntry
from .const import (
    CONF_BACKEND,
    CONF_MODEL,
    CONF_REUSE_CONVERSATION,
    CONF_TIMEOUT,
    DEFAULT_BACKEND,
    DEFAULT_MODEL,
    DEFAULT_REUSE_CONVERSATION,
    DEFAULT_TIMEOUT,
    DOMAIN,
    SUBENTRY_TYPE_PROFILE,
)
from .coordinator import AgyAssistBridgeError, AgyAssistCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: AgyAssistConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Antigravity Desktop conversation entities."""
    coordinator = config_entry.runtime_data
    profile_subentries = [
        sub
        for sub in config_entry.subentries.values()
        if sub.subentry_type == SUBENTRY_TYPE_PROFILE
    ]

    if not profile_subentries:
        async_add_entities(
            [
                AgyAssistConversationEntity(
                    coordinator=coordinator,
                    entry=config_entry,
                    subentry=None,
                )
            ]
        )
        return

    for subentry in profile_subentries:
        async_add_entities(
            [
                AgyAssistConversationEntity(
                    coordinator=coordinator,
                    entry=config_entry,
                    subentry=subentry,
                )
            ],
            config_subentry_id=subentry.subentry_id,
        )


class AgyAssistConversationEntity(conversation.ConversationEntity):
    """Antigravity Desktop conversation agent."""

    _attr_has_entity_name = True
    _attr_name = None

    def __init__(
        self,
        coordinator: AgyAssistCoordinator,
        entry: ConfigEntry,
        subentry: ConfigSubentry | None,
    ) -> None:
        """Initialize the conversation entity."""
        self.coordinator = coordinator
        self.entry = entry
        self.subentry = subentry

        if subentry is not None:
            self._attr_unique_id = f"{entry.entry_id}_{subentry.subentry_id}"
            device_name = subentry.title
            identifier = f"{entry.entry_id}_{subentry.subentry_id}"
        else:
            self._attr_unique_id = entry.entry_id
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
    def supported_languages(self) -> list[str] | Literal["*"]:
        """Return supported languages."""
        return MATCH_ALL

    @property
    def _profile_config(self) -> Mapping[str, Any]:
        """Return live profile settings from subentry or legacy entry options."""
        if self.subentry is not None:
            live = self.entry.subentries.get(self.subentry.subentry_id)
            if live is not None:
                return live.data
            return self.subentry.data
        return self.entry.options

    def _resolve_area_name(self, device_id: str | None) -> str | None:
        """Look up the area name for the calling Assist satellite/device."""
        if not device_id or self.hass is None:
            return None
        dev_reg = dr.async_get(self.hass)
        device = dev_reg.async_get(device_id)
        if not device or not device.area_id:
            return None
        area_reg = ar.async_get(self.hass)
        area = area_reg.async_get_area(device.area_id)
        return area.name if area else None

    async def _async_handle_message(
        self,
        user_input: conversation.ConversationInput,
        chat_log: conversation.ChatLog,
    ) -> conversation.ConversationResult:
        """Send a user message to the Antigravity Desktop bridge and return the reply."""
        cfg = self._profile_config
        backend = str(cfg.get(CONF_BACKEND, DEFAULT_BACKEND))
        model = str(cfg.get(CONF_MODEL, DEFAULT_MODEL))
        timeout_seconds = int(cfg.get(CONF_TIMEOUT, DEFAULT_TIMEOUT))
        reuse_conversation = bool(
            cfg.get(CONF_REUSE_CONVERSATION, DEFAULT_REUSE_CONVERSATION)
        )

        profile_id = self.subentry.subentry_id if self.subentry else "default"
        profile_name = self.subentry.title if self.subentry else self.entry.title

        payload = {
            "text": user_input.text,
            "backend": backend,
            "model": model,
            "timeout_seconds": timeout_seconds,
            "conversation_id": user_input.conversation_id,
            "reuse_conversation": reuse_conversation,
            "profile_id": profile_id,
            "profile_name": profile_name,
            "language": user_input.language,
            "device_id": user_input.device_id,
            "area_name": self._resolve_area_name(user_input.device_id),
        }

        intent_response = intent.IntentResponse(language=user_input.language)

        try:
            data = await self.coordinator.async_call_assist(
                payload, timeout_seconds, profile_id=profile_id
            )
        except AgyAssistBridgeError as err:
            intent_response.async_set_error(
                intent.IntentResponseErrorCode.FAILED_TO_HANDLE,
                str(err),
            )
            return conversation.ConversationResult(
                response=intent_response,
                conversation_id=user_input.conversation_id,
            )

        reply = str(data.get("reply") or "").strip()
        if not reply:
            reply = "Antigravity did not return a response."

        intent_response.async_set_speech(reply)
        return conversation.ConversationResult(
            response=intent_response,
            conversation_id=user_input.conversation_id,
        )
