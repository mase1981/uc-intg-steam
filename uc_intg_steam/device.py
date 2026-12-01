"""Steam account device."""

import asyncio
import logging
import time
from typing import Any

from ucapi_framework import DeviceEvents, PollingDevice

from uc_intg_steam.client import SteamAPIError, SteamClient
from uc_intg_steam.config import SteamConfig

_LOG = logging.getLogger(__name__)

NOW_PLAYING_ENTITY_ID = "steam_currently_playing"
FRIENDS_ENTITY_ID = "steam_friends"

_POLL_INTERVAL = 30
_RETRY_MAX = 300
_FAILURES_BEFORE_UNAVAILABLE = 3


class SteamDevice(PollingDevice):
    def __init__(self, device_config: SteamConfig, **kwargs: Any) -> None:
        super().__init__(device_config, poll_interval=_POLL_INTERVAL, **kwargs)
        self._device_config = device_config
        self._client = SteamClient(device_config.steam_api_key, device_config.steam_id)
        self._connect_lock = asyncio.Lock()
        self._client_lock = asyncio.Lock()
        self._state = "UNAVAILABLE"
        self._failures = 0
        self._retry_at = 0.0
        self.game: dict[str, Any] = {}
        self.friends: list[dict[str, Any]] | None = None

    @property
    def identifier(self) -> str:
        return self._device_config.identifier

    @property
    def name(self) -> str:
        return self._device_config.name

    @property
    def address(self) -> str:
        return "api.steampowered.com"

    @property
    def log_id(self) -> str:
        return self.name

    @property
    def state(self) -> str:
        return self._state

    def _wanted(self, entity_id: str) -> bool:
        if self.driver is None:
            return True
        return self.driver.api.configured_entities.contains(entity_id)

    async def connect(self) -> bool:
        async with self._connect_lock:
            return await super().connect()

    async def establish_connection(self) -> None:
        await self._refresh()

    async def poll_device(self) -> None:
        if self._failures and time.monotonic() < self._retry_at:
            return
        await self._refresh()

    async def refresh_now(self) -> None:
        await self._refresh()

    async def _refresh(self) -> None:
        try:
            async with self._client_lock:
                game_data, image_url = await self._client.get_currently_playing()
                friends = None
                if self._wanted(FRIENDS_ENTITY_ID):
                    friends = await self._client.get_online_friends()
            self.game = {"name": game_data["name"], "image_url": image_url} if game_data else {}
            if friends is not None:
                self.friends = friends
            if self._state == "UNAVAILABLE":
                _LOG.info("[%s] Steam API reachable", self.log_id)
            self._failures = 0
            self._state = "ON"
        except SteamAPIError as err:
            self._failures += 1
            delay = min(_POLL_INTERVAL * 2 ** (self._failures - 1), _RETRY_MAX)
            self._retry_at = time.monotonic() + delay
            _LOG.warning("[%s] Steam API error (%d): %s", self.log_id, self._failures, err)
            if self._failures >= _FAILURES_BEFORE_UNAVAILABLE and self._state != "UNAVAILABLE":
                self._state = "UNAVAILABLE"
                self.events.emit(DeviceEvents.DISCONNECTED, self.identifier)
        self.push_update()

    async def disconnect(self) -> None:
        async with self._connect_lock:
            async with self._client_lock:
                await self._client.close()
            self._state = "UNAVAILABLE"
            self._failures = 0
            await super().disconnect()
