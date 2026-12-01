"""Steam setup flow."""

import logging
from typing import Any

from ucapi import RequestUserInput
from ucapi_framework import BaseSetupFlow

from uc_intg_steam.client import SteamAPIError, SteamClient
from uc_intg_steam.config import STEAM_DEVICE_ID, SteamConfig

_LOG = logging.getLogger(__name__)

_INSTRUCTIONS = (
    "Before proceeding, you need to get your Steam credentials:\n\n"
    "STEAM WEB API KEY:\n"
    "1. Go to https://steamcommunity.com/dev/apikey\n"
    "2. Sign in with your Steam account\n"
    "3. Enter any domain name (e.g., localhost)\n"
    "4. Copy the generated API key\n\n"
    "STEAM ID (64-bit):\n"
    "1. Go to https://steamid.io/\n"
    "2. Enter your Steam profile URL or username\n"
    "3. Copy the 'steamID64' number (17 digits)"
)


class SteamSetupFlow(BaseSetupFlow[SteamConfig]):
    def get_manual_entry_form(self, error: str = "") -> RequestUserInput:
        existing = self.selected_config_entry
        settings: list[dict[str, Any]] = []
        if error:
            settings.append(
                {
                    "id": "error",
                    "label": {"en": "Error"},
                    "field": {"label": {"value": {"en": error}}},
                }
            )
        settings += [
            {
                "id": "instructions",
                "label": {"en": "Setup Instructions"},
                "field": {"label": {"value": {"en": _INSTRUCTIONS}}},
            },
            {
                "id": "steam_api_key",
                "label": {"en": "Steam Web API Key"},
                "field": {"text": {"value": ""}},
            },
            {
                "id": "steam_id",
                "label": {"en": "Steam ID (64-bit)"},
                "field": {"text": {"value": existing.steam_id if existing else ""}},
            },
        ]
        return RequestUserInput({"en": "Steam Integration Setup"}, settings)

    async def query_device(self, input_values: dict[str, Any]) -> SteamConfig | RequestUserInput:
        api_key = str(input_values.get("steam_api_key", "")).strip()
        steam_id = str(input_values.get("steam_id", "")).strip()
        if not api_key:
            return self.get_manual_entry_form("Steam Web API Key is required.")
        if not steam_id.isdigit() or int(steam_id) <= 0:
            return self.get_manual_entry_form("Steam ID must be the 17-digit steamID64 number.")

        client = SteamClient(api_key, steam_id)
        try:
            players = await client.get_player_summaries()
        except SteamAPIError as err:
            _LOG.error("Steam API test failed: %s", err)
            return self.get_manual_entry_form(f"Could not connect to the Steam API: {err}")
        finally:
            await client.close()

        if not players:
            return self.get_manual_entry_form("Steam returned no player for this Steam ID.")
        _LOG.info("Steam API test successful for user: %s", players[0].get("personaname", "Unknown"))
        return SteamConfig(identifier=STEAM_DEVICE_ID, name="Steam", steam_api_key=api_key, steam_id=steam_id)
