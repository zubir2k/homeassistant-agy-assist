"""Unit tests for Antigravity Desktop Assist."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPONENT = ROOT / "custom_components" / "agy_assist"


def _keys_shape(obj: dict) -> dict:
    return {
        k: _keys_shape(v) if isinstance(v, dict) else None
        for k, v in obj.items()
    }


def test_manifest_hassfest_order() -> None:
    """Ensure manifest.json follows Hassfest key ordering."""
    manifest = json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8"))
    keys = list(manifest.keys())
    assert keys[0] == "domain"
    assert keys[1] == "name"
    assert keys[2:] == sorted(keys[2:])
    assert manifest["domain"] == "agy_assist"
    assert manifest["quality_scale"] == "silver"


def test_translation_parity() -> None:
    """Ensure strings.json, en.json, and ms.json have identical key structures."""
    strings = json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8"))
    en = json.loads(
        (COMPONENT / "translations" / "en.json").read_text(encoding="utf-8")
    )
    ms = json.loads(
        (COMPONENT / "translations" / "ms.json").read_text(encoding="utf-8")
    )
    assert _keys_shape(strings) == _keys_shape(en)
    assert _keys_shape(en) == _keys_shape(ms)
