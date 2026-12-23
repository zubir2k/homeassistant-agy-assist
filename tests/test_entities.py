"""Tests for Antigravity Assist setup, entities, coordinator, conversation, and AI Task."""

from __future__ import annotations

import base64

import pytest
import voluptuous as vol

from homeassistant.components import ai_task, conversation
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.agy_assist.const import DOMAIN
from custom_components.agy_assist.coordinator import AgyAssistBridgeError

from .conftest import TEST_BRIDGE_URL


async def test_setup_unload_and_telemetry_sensors(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Test entry setup, health binary_sensor, diagnostic sensors, and unload."""
    aioclient_mock.get(
        f"{TEST_BRIDGE_URL}/health",
        json={"ok": True, "antigravity_running": True, "default_model": "flash"},
    )
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED
    sub_id = next(iter(mock_config_entry.subentries))
    ent_reg = er.async_get(hass)

    conn_id = ent_reg.async_get_entity_id(
        "binary_sensor", DOMAIN, f"{mock_config_entry.entry_id}_{sub_id}_connected"
    )
    req_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, f"{mock_config_entry.entry_id}_{sub_id}_requests_total"
    )
    err_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, f"{mock_config_entry.entry_id}_{sub_id}_errors_total"
    )
    assert conn_id and req_id and err_id
    assert hass.states.get(conn_id).state == "on"
    assert hass.states.get(req_id).state == "0"
    assert hass.states.get(err_id).state == "0"

    # Bridge returns non-JSON 502 on /health -> binary_sensor flips to off cleanly
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{TEST_BRIDGE_URL}/health", status=502, text="Bad Gateway")
    await mock_config_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(conn_id).state == "off"

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED


async def test_coordinator_assist_and_reauth_on_401(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Test /v1/assist updates telemetry and HTTP 401 starts reauth flow cleanly."""
    aioclient_mock.get(
        f"{TEST_BRIDGE_URL}/health",
        json={"ok": True, "antigravity_running": True, "default_model": "flash"},
    )
    aioclient_mock.post(
        f"{TEST_BRIDGE_URL}/v1/assist",
        json={"reply": "All lights are off."},
    )
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    sub_id = next(iter(mock_config_entry.subentries))
    coordinator = mock_config_entry.runtime_data

    res = await coordinator.async_call_assist(
        {"text": "Status?"}, timeout_seconds=30, profile_id=sub_id
    )
    assert res["reply"] == "All lights are off."
    assert coordinator.get_stats(sub_id).requests_total == 1
    assert coordinator.get_stats(sub_id).errors_total == 0

    # HTTP 401 starts reauth flow and raises AgyAssistBridgeError (not uncaught ConfigEntryAuthFailed)
    aioclient_mock.clear_requests()
    aioclient_mock.post(
        f"{TEST_BRIDGE_URL}/v1/assist",
        status=401,
        json={"error": "Unauthorized"},
    )
    with pytest.raises(AgyAssistBridgeError, match="Invalid Bearer token"):
        await coordinator.async_call_assist(
            {"text": "Hello"}, timeout_seconds=30, profile_id=sub_id
        )
    await hass.async_block_till_done()
    assert coordinator.get_stats(sub_id).errors_total == 1
    assert len(hass.config_entries.flow.async_progress_by_handler(DOMAIN)) == 1


async def test_conversation_and_ai_task_entities(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Test conversation message handling and AI Task data/image generation."""
    aioclient_mock.get(
        f"{TEST_BRIDGE_URL}/health",
        json={"ok": True, "antigravity_running": True, "default_model": "flash"},
    )
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    sub_id = next(iter(mock_config_entry.subentries))
    ent_reg = er.async_get(hass)
    conv_id = ent_reg.async_get_entity_id(
        "conversation", DOMAIN, f"{mock_config_entry.entry_id}_{sub_id}"
    )
    task_id = ent_reg.async_get_entity_id(
        "ai_task", DOMAIN, f"{mock_config_entry.entry_id}_{sub_id}_ai_task"
    )
    assert conv_id and task_id

    # Conversation reply
    aioclient_mock.post(
        f"{TEST_BRIDGE_URL}/v1/assist",
        json={"reply": "Good morning!"},
    )
    conv_res = await conversation.async_converse(
        hass,
        text="Hello",
        conversation_id="conv-1",
        context=Context(),
        agent_id=conv_id,
    )
    assert conv_res.response.speech["plain"]["speech"] == "Good morning!"

    # AI Task structured JSON (with markdown code fences)
    aioclient_mock.clear_requests()
    aioclient_mock.post(
        f"{TEST_BRIDGE_URL}/v1/assist",
        json={"reply": '```json\n{"doors_open": 0}\n```'},
    )
    data_res = await ai_task.async_generate_data(
        hass,
        task_name="Door check",
        entity_id=task_id,
        instructions="Count open doors",
        structure=vol.Schema({vol.Required("doors_open"): int}),
    )
    assert data_res.data == {"doors_open": 0}

    # AI Task image generation (with data URI prefix + invalid base64 error)
    png_bytes = b"\x89PNG\r\n\x1a\nfake"
    aioclient_mock.clear_requests()
    aioclient_mock.post(
        f"{TEST_BRIDGE_URL}/v1/generate-image",
        json={
            "image_base64": f"data:image/png;base64,{base64.b64encode(png_bytes).decode()}",
            "mime_type": "image/png",
        },
    )
    img_res = await ai_task.async_generate_image(
        hass,
        task_name="Draw cat",
        entity_id=task_id,
        instructions="A cat",
    )
    assert isinstance(img_res, dict)
    assert img_res["mime_type"] == "image/png"
    assert img_res.get("media_source_id")

    # Corrupted base64 raises HomeAssistantError
    aioclient_mock.clear_requests()
    aioclient_mock.post(
        f"{TEST_BRIDGE_URL}/v1/generate-image",
        json={"image_base64": "!!!not-valid-base64!!!", "mime_type": "image/png"},
    )
    with pytest.raises(HomeAssistantError, match="invalid base64"):
        await ai_task.async_generate_image(
            hass,
            task_name="Broken",
            entity_id=task_id,
            instructions="Broken",
        )
