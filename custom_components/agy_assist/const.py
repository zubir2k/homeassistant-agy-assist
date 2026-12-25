"""Constants for the Antigravity Assist integration."""

DOMAIN = "agy_assist"
VERSION = "0.3.1"

CONF_BRIDGE_URL = "bridge_url"
CONF_API_TOKEN = "api_token"
CONF_BRIDGE_TYPE = "bridge_type"
CONF_BACKEND = "backend"
CONF_MODEL = "model"
CONF_TIMEOUT = "timeout"
CONF_REUSE_CONVERSATION = "reuse_conversation"
CONF_PROFILE_NAME = "name"

BRIDGE_TYPE_AGY_BRIDGE = "agy_bridge"
BRIDGE_TYPE_HA_ANTIGRAVITY_APP = "ha_antigravity_app"

SUBENTRY_TYPE_PROFILE = "profile"

DEFAULT_BRIDGE_URL = "http://192.168.0.179:8766"
DEFAULT_BACKEND = "auto"
DEFAULT_MODEL = "default"
DEFAULT_TIMEOUT = 90
DEFAULT_REUSE_CONVERSATION = False
DEFAULT_PROFILE_NAME = "Antigravity Assist"

BACKENDS = ["auto", "desktop", "cli"]
MODELS = ["default", "flash_lite", "flash", "pro"]
