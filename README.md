![Antigravity Assist](custom_components/agy_assist/brand/logo.png)

[![GitHub Repo stars](https://raw.githubusercontent.com/zubir2k/homeassistant-agy-assist/badges/stars.svg)](https://github.com/zubir2k/homeassistant-agy-assist/stargazers)
[![hacs_badge](https://raw.githubusercontent.com/zubir2k/homeassistant-agy-assist/badges/hacs-default.svg)](https://github.com/hacs/default)
[![hacs_badge](https://raw.githubusercontent.com/zubir2k/homeassistant-agy-assist/badges/hacs-integration.svg)](https://github.com/hacs/integration)
[![Download Count](https://raw.githubusercontent.com/zubir2k/homeassistant-agy-assist/badges/installs.svg)](https://analytics.home-assistant.io/)
[![Buy](https://raw.githubusercontent.com/zubir2k/homeassistant-agy-assist/badges/belanja-coffee.svg)](https://zubirco.de/buymecoffee)
[![GitHub Release](https://raw.githubusercontent.com/zubir2k/homeassistant-agy-assist/badges/release.svg)](https://github.com/zubir2k/homeassistant-agy-assist/releases/)

> [!Note]
> Requires Home Assistant 2025.8 or newer. On Home Assistant 2026.11+ it installs from **Settings > Marketplace**.

> [!IMPORTANT]
> **Backend Required:** This integration connects to Antigravity via **[zubir2k/agy-bridge](https://github.com/zubir2k/agy-bridge)** (Windows `.exe`, macOS `.dmg`, or Docker), the **[zubir2k/ha-addon](https://github.com/zubir2k/ha-addon)** HAOS Add-on, or **[morhimi/ha-antigravity-app](https://github.com/morhimi/ha-antigravity-app)** (`:8120` REST API).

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
- **Health & Quota Telemetry**: Includes `Antigravity connected` (`binary_sensor`), `Requests`, `Errors`, `Last response time` diagnostic sensors, and **Account Quota `%` sensors** (Gemini 5h/Weekly & Claude/GPT 5h/Weekly remaining).

## Installation

### 1. Start a Backend (Required)

Choose the option that matches where Antigravity runs:
- **Home Assistant OS Add-on (`morhimi/ha-antigravity-app`, `:8120`):** If you already run **[morhimi/ha-antigravity-app](https://github.com/morhimi/ha-antigravity-app)**, `homeassistant-agy-assist` auto-detects it at `http://68eea963-antigravity:8120` (no extra bridge add-on or token needed by default; supports Assist, `ai_task.generate_data`, and quota sensors).
- **Home Assistant OS Add-on (`zubir2k/ha-addon`, `:8766`):** Add **[zubir2k/ha-addon](https://github.com/zubir2k/ha-addon)** to your HA Add-on Store and install **Antigravity Bridge (`agy-bridge`)**.
- **Windows / macOS Desktop (`zubir2k/agy-bridge`):** Download `AgyAssistBridge-windows.zip` or `AgyAssistBridge-macos.dmg` from **[zubir2k/agy-bridge](https://github.com/zubir2k/agy-bridge)** and run on the machine hosting Antigravity Desktop.
- **Docker (`ghcr.io/zubir2k/agy-bridge`):** Run on the Linux/NAS host where `agy` CLI is installed.

### 2. Install the Home Assistant Integration (Marketplace / HACS)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=zubir2k&repository=homeassistant-agy-assist&category=integration)

1. Open **Settings > Marketplace** (Home Assistant 2026.11+) or **HACS**, search for **Antigravity Assist**, and install it (or click the badge above; if it doesn't appear yet, add `https://github.com/zubir2k/homeassistant-agy-assist` as a custom repository of type **Integration** as a fallback).
2. Restart Home Assistant.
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

<a href="https://home-assistant.my">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/zubir2k/.github/main/assets/ha-malaysia-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/zubir2k/.github/main/assets/ha-malaysia.png">
    <img alt="Home Assistant Malaysia" src="https://raw.githubusercontent.com/zubir2k/.github/main/assets/ha-malaysia.png" width="240">
  </picture>
</a>

## 📄 License

[MIT License](LICENSE)
