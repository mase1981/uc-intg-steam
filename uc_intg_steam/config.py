"""Configuration for the Steam integration."""

import json
import logging
import os
import shutil
from dataclasses import dataclass
from typing import Any

from ucapi_framework import BaseConfigManager, get_config_path

_LOG = logging.getLogger(__name__)

STEAM_DEVICE_ID = "steam"
_CONFIG_FILE = "config.json"


@dataclass
class SteamConfig:
    identifier: str = STEAM_DEVICE_ID
    name: str = "Steam"
    steam_api_key: str = ""
    steam_id: str = ""


class SteamConfigManager(BaseConfigManager[SteamConfig]):
    pass


def resolve_config_dir(api_dir: str) -> str:
    """Keep using the directory that already holds config.json from earlier versions."""
    if api_dir and os.path.isfile(os.path.join(api_dir, _CONFIG_FILE)):
        return api_dir
    return get_config_path(api_dir)


def migrate_legacy_config(config_dir: str) -> None:
    """Convert the pre-1.1.0 flat config.json into the framework device list."""
    path = os.path.join(config_dir, _CONFIG_FILE)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return

    api_key = str(data.get("steam_api_key") or "").strip()
    steam_id = str(data.get("steam_id") or "").strip()
    migrated: list[dict[str, Any]] = []
    if api_key and steam_id:
        migrated.append(
            {
                "identifier": STEAM_DEVICE_ID,
                "name": "Steam",
                "steam_api_key": api_key,
                "steam_id": steam_id,
            }
        )

    try:
        backup = path + ".v1.bak"
        if not os.path.exists(backup):
            shutil.copy2(path, backup)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(migrated, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        _LOG.info("Migrated legacy configuration (%d account)", len(migrated))
    except OSError as err:
        _LOG.error("Could not migrate legacy configuration: %s", err)
