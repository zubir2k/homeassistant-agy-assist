![Antigravity Assist](custom_components/agy_assist/brand/logo.png)

[![GitHub Repo stars](https://img.shields.io/github/stars/zubir2k/homeassistant-agy-assist?style=social)](https://github.com/zubir2k/homeassistant-agy-assist/stargazers)
[![hacs_badge](https://img.shields.io/badge/HACS-Integration-41BDF5.svg)](https://github.com/hacs/integration)
![GitHub all releases](https://img.shields.io/badge/dynamic/json?color=41BDF5&logo=home-assistant&label=Download%20Count&suffix=%20installs&cacheSeconds=15600&url=https://analytics.home-assistant.io/custom_integrations.json&query=$.agy_assist.total)
[![Buy](https://img.shields.io/badge/Belanja-Coffee-yellow.svg)](https://zubirco.de/buymecoffee)
[![GitHub Release](https://img.shields.io/github/release/zubir2k/homeassistant-agy-assist.svg)](https://github.com/zubir2k/homeassistant-agy-assist/releases/)

> [!Note]
> Requires Home Assistant 2025.8 or newer. On Home Assistant 2026.11+ it installs from **Settings > Marketplace**.

> [!IMPORTANT]
> **Bridge Required (`agy-bridge`):** This integration requires `agy-bridge` running on the **same machine** as your Antigravity Desktop app or `agy` CLI — via **[zubir2k/agy-bridge](https://github.com/zubir2k/agy-bridge)** (Windows `.exe` or Docker) or the **[zubir2k/ha-addon](https://github.com/zubir2k/ha-addon)** Home Assistant OS Add-on.

> [!WARNING]
> **Unofficial.** Desktop mode relies on Antigravity Desktop internals (`ConversationService`, `agentapi`, and daemon hub files) just like [agy-desktop-mcp](https://github.com/zubir2k/agy-desktop-mcp). An Antigravity update may change these internals.

Connects **Home Assistant Assist** and **AI Tasks** directly to your **Antigravity Desktop** app or **`agy` CLI** via `agy-bridge`.

## Features

- **Conversation Agent (`conversation`)**: Appears in **Settings > Voice assistants** for Assist voice/chat pipelines.
- **AI Data & Image Tasks (`ai_task`)**: Supports both `ai_task.generate_data` (plain text & structured JSON) and `ai_task.generate_image`.
- **Dual Backend (`auto` / `desktop` / `cli`)**: Choose between Antigravity Desktop, `agy` CLI (`agy -p`), or `auto` (Desktop when open, CLI fallback).
- **Dynamic Model Discovery**: Automatically populates available models from the connected `agy-bridge` instance.
- **Model Profile Subentries**: Add multiple profiles (e.g. fast model for voice, reasoning model for AI Tasks) under one bridge connection.
- **Single-Window or Fresh Chats**: Start fresh `Assist: <prompt>` chats or toggle **Reuse single conversation window** per profile.
- **Health & Telemetry**: Includes `Antigravity connected` (`binary_sensor`) plus `Requests`, `Errors`, and `Last response time` diagnostic sensors.

## Installation

### 1. Start `agy-bridge` (Required)

Choose the option that matches where Antigravity runs:
- **Home Assistant OS Add-on (no PC/NAS needed):** Add **[zubir2k/ha-addon](https://github.com/zubir2k/ha-addon)** to your HA Add-on Store and install **Antigravity Bridge (`agy-bridge`)**.
- **Windows System Tray (`AgyAssistBridge.exe`):** Download from **[zubir2k/agy-bridge](https://github.com/zubir2k/agy-bridge)** and run on the PC hosting Antigravity Desktop.
- **Docker (`ghcr.io/zubir2k/agy-bridge`):** Run on the Linux/NAS host where `agy` CLI is installed.

### 2. Install the Home Assistant Integration (Marketplace / HACS)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=zubir2k&repository=homeassistant-agy-assist&category=integration)

1. Click the badge above, or open **Settings > Marketplace** (Home Assistant 2026.11+) / **HACS > Integrations** and add `https://github.com/zubir2k/homeassistant-agy-assist` as a custom repository (Category: **Integration**).
2. Download **Antigravity Assist** and restart Home Assistant.
3. Or copy `custom_components/agy_assist` into your Home Assistant `config/custom_components/agy_assist` directory and restart Home Assistant.

## Setup

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=agy_assist)

1. Go to **Settings > Devices & services > Add integration** and search for **Antigravity Assist**.
2. Enter your **Bridge URL** (e.g. `http://192.168.1.100:8766`) and **Bearer Token** (use **Copy Bridge URL & Token** from the `AgyAssistBridge.exe` tray menu).
3. In Step 2, choose your **Backend**, **Model** (populated from the bridge), **Response timeout**, and **Reuse single conversation window**.
4. Open **Settings > Voice assistants** and select your **Antigravity Assist** conversation agent.
   - Tip: Keep **Prefer handling commands locally** enabled so simple device commands run instantly on Home Assistant while complex queries go to Antigravity.

## Example Automation

```yaml
action: ai_task.generate_data
target:
  entity_id: ai_task.antigravity_desktop_ai_task
data:
  task_name: Morning summary
  instructions: Summarize today's weather and any open doors in one short sentence.
response_variable: result
```

## 🗑️ Removal

1. Go to **Settings > Devices & services**, open **Antigravity Assist**, and click **Delete**.
2. Open **Settings > Marketplace** (Home Assistant 2026.11+) or **HACS**, find **Antigravity Assist**, and select **Remove** (or delete `custom_components/agy_assist`).
3. Restart Home Assistant.

## 🎖️ Credits & Attribution

- Powered by **[agy-bridge](https://github.com/zubir2k/agy-bridge)** and **Google Antigravity**.

## 📢 Join us

Join the Malaysian smart home community at [Home Assistant Malaysia](https://www.facebook.com/groups/homeassistantmalaysia).

## 📄 License

[MIT License](LICENSE)
