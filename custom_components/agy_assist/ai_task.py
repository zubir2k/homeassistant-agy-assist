"""AI Task platform for Antigravity Desktop Assist."""

from __future__ import annotations

import base64
import binascii
from collections.abc import Mapping
import json
from typing import Any

from homeassistant.components import ai_task, conversation
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import AgyAssistConfigEntry
from .const import (
    CONF_BACKEND,
    CONF_MODEL,
    CONF_TIMEOUT,
    DEFAULT_BACKEND,
    DEFAULT_MODEL,
    DEFAULT_TIMEOUT,
    SUBENTRY_TYPE_PROFILE,
)
from .coordinator import AgyAssistBridgeError, AgyAssistCoordinator
from .entity import build_device_info

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: AgyAssistConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Antigravity Desktop AI Task entities."""
    coordinator = config_entry.runtime_data
    profile_subentries = [
        sub
        for sub in config_entry.subentries.values()
        if sub.subentry_type == SUBENTRY_TYPE_PROFILE
    ]

    if not profile_subentries:
        async_add_entities(
            [
                AgyAssistAITaskEntity(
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
                AgyAssistAITaskEntity(
                    coordinator=coordinator,
                    entry=config_entry,
                    subentry=subentry,
                )
            ],
            config_subentry_id=subentry.subentry_id,
        )


def _describe_structure(schema: Any) -> Any:
    """Convert a voluptuous Schema into a JSON-serializable description."""
    inner = getattr(schema, "schema", schema)
    if isinstance(inner, dict):
        out: dict[str, Any] = {}
        for key, val in inner.items():
            key_name = getattr(key, "schema", key)
            desc = getattr(key, "description", None)
            val_desc = _describe_structure(val)
            out[str(key_name)] = (
                {"type": val_desc, "description": desc} if desc else val_desc
            )
        return out
    if isinstance(inner, type):
        return inner.__name__
    return str(inner)


def _strip_code_fences(text: str) -> str:
    """Strip optional markdown JSON fences from a model response."""
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return stripped


class AgyAssistAITaskEntity(ai_task.AITaskEntity):
    """Antigravity Desktop AI Task entity."""

    _attr_has_entity_name = True
    _attr_translation_key = "ai_task"
    _attr_supported_features = (
        ai_task.AITaskEntityFeature.GENERATE_DATA
        | ai_task.AITaskEntityFeature.GENERATE_IMAGE
    )

    def __init__(
        self,
        coordinator: AgyAssistCoordinator,
        entry: ConfigEntry,
        subentry: ConfigSubentry | None,
    ) -> None:
        """Initialize the AI Task entity."""
        self.coordinator = coordinator
        self.entry = entry
        self.subentry = subentry

        if subentry is not None:
            self._attr_unique_id = f"{entry.entry_id}_{subentry.subentry_id}_ai_task"
        else:
            self._attr_unique_id = f"{entry.entry_id}_ai_task"

        self._attr_device_info = build_device_info(entry, subentry)

    @property
    def _profile_config(self) -> Mapping[str, Any]:
        """Return live profile settings from subentry or legacy entry options."""
        if self.subentry is not None:
            live = self.entry.subentries.get(self.subentry.subentry_id)
            if live is not None:
                return live.data
            return self.subentry.data
        return self.entry.options

    async def _async_generate_data(
        self,
        task: ai_task.GenDataTask,
        chat_log: conversation.ChatLog,
    ) -> ai_task.GenDataTaskResult:
        """Handle a generate data task."""
        cfg = self._profile_config
        backend = str(cfg.get(CONF_BACKEND, DEFAULT_BACKEND))
        model = str(cfg.get(CONF_MODEL, DEFAULT_MODEL))
        timeout_seconds = int(cfg.get(CONF_TIMEOUT, DEFAULT_TIMEOUT))

        prompt_text = task.instructions
        if task.structure is not None:
            schema_desc = json.dumps(
                _describe_structure(task.structure),
                indent=2,
            )
            prompt_text = (
                f"{task.instructions}\n\n"
                "Return ONLY valid JSON matching this schema (no extra prose):\n"
                f"{schema_desc}"
            )

        payload = {
            "text": prompt_text,
            "backend": backend,
            "model": model,
            "timeout_seconds": timeout_seconds,
            "conversation_id": chat_log.conversation_id,
            "reuse_conversation": False,
        }

        profile_id = self.subentry.subentry_id if self.subentry else "default"

        try:
            data = await self.coordinator.async_call_assist(
                payload, timeout_seconds, profile_id=profile_id
            )
        except AgyAssistBridgeError as err:
            raise HomeAssistantError(str(err)) from err

        reply = str(data.get("reply") or "").strip()
        if not reply:
            raise HomeAssistantError("Antigravity Desktop returned an empty response.")

        if task.structure is not None:
            cleaned = _strip_code_fences(reply)
            try:
                parsed = json.loads(cleaned)
            except json.JSONDecodeError as err:
                raise HomeAssistantError(
                    f"Antigravity Desktop did not return valid JSON: {err}"
                ) from err
            return ai_task.GenDataTaskResult(
                conversation_id=chat_log.conversation_id,
                data=parsed,
            )

        return ai_task.GenDataTaskResult(
            conversation_id=chat_log.conversation_id,
            data=reply,
        )

    async def _async_generate_image(
        self,
        task: ai_task.GenImageTask,
        chat_log: conversation.ChatLog,
    ) -> ai_task.GenImageTaskResult:
        """Handle a generate image task."""
        cfg = self._profile_config
        backend = str(cfg.get(CONF_BACKEND, DEFAULT_BACKEND))
        model = str(cfg.get(CONF_MODEL, DEFAULT_MODEL))
        timeout_seconds = int(cfg.get(CONF_TIMEOUT, DEFAULT_TIMEOUT))
        profile_id = self.subentry.subentry_id if self.subentry else "default"

        payload = {
            "instructions": task.instructions,
            "backend": backend,
            "model": model,
            "timeout_seconds": timeout_seconds,
        }

        try:
            data = await self.coordinator.async_generate_image(
                payload, timeout_seconds, profile_id=profile_id
            )
        except AgyAssistBridgeError as err:
            raise HomeAssistantError(str(err)) from err

        b64 = str(data.get("image_base64") or "").strip()
        if not b64:
            raise HomeAssistantError("Antigravity did not return image data.")
        if b64.startswith("data:") and "," in b64:
            b64 = b64.split(",", 1)[1]

        try:
            image_bytes = base64.b64decode(b64, validate=True)
        except (binascii.Error, ValueError) as err:
            raise HomeAssistantError(
                "Antigravity returned invalid base64 image data."
            ) from err

        return ai_task.GenImageTaskResult(
            image_data=image_bytes,
            conversation_id=chat_log.conversation_id,
            mime_type=str(data.get("mime_type") or "image/png"),
        )
