"""Steam Web API client."""

import asyncio
import logging
import time
from typing import Any

import aiohttp

_LOG = logging.getLogger(__name__)

_BASE_URL = "http://api.steampowered.com"
_MIN_REQUEST_INTERVAL = 1.0
_TIMEOUT = aiohttp.ClientTimeout(total=30)


class SteamAPIError(Exception):
    """Raised when the Steam API cannot be reached or rejects a request."""


class SteamAccessDenied(SteamAPIError):
    """Raised when the Steam API denies access (private profile or friends list)."""


class SteamClient:
    def __init__(self, api_key: str, steam_id: str) -> None:
        self.api_key = api_key
        self.steam_id = steam_id
        self._session: aiohttp.ClientSession | None = None
        self._throttle_lock = asyncio.Lock()
        self._last_request = 0.0

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=_TIMEOUT)
        return self._session

    async def _make_request(self, endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
        params = {**params, "key": self.api_key, "format": "json"}
        url = f"{_BASE_URL}/{endpoint}"
        async with self._throttle_lock:
            wait = _MIN_REQUEST_INTERVAL - (time.monotonic() - self._last_request)
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_request = time.monotonic()
        try:
            session = await self._get_session()
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json(content_type=None)
                    return data if isinstance(data, dict) else {}
                if response.status == 401:
                    raise SteamAPIError("Invalid API key")
                if response.status == 403:
                    raise SteamAccessDenied("Access denied - check Steam ID and privacy settings")
                if response.status in (502, 503, 504):
                    raise SteamAPIError(f"Steam servers temporarily unavailable (HTTP {response.status})")
                raise SteamAPIError(f"API request failed with status {response.status}")
        except SteamAPIError:
            raise
        except (aiohttp.ClientError, TimeoutError, ValueError, OSError) as err:
            raise SteamAPIError(f"Network error: {err}") from err

    async def get_player_summaries(self, steam_ids: list[str] | None = None) -> list[dict[str, Any]]:
        params = {"steamids": ",".join(steam_ids or [self.steam_id])}
        data = await self._make_request("ISteamUser/GetPlayerSummaries/v0002/", params)
        players = data.get("response", {}).get("players", []) if isinstance(data.get("response"), dict) else []
        return [player for player in players if isinstance(player, dict)] if isinstance(players, list) else []

    async def get_friend_ids(self) -> list[str]:
        params = {"steamid": self.steam_id, "relationship": "friend"}
        try:
            data = await self._make_request("ISteamUser/GetFriendList/v0001/", params)
        except SteamAccessDenied:
            _LOG.warning("Friends list not accessible - profile may be private")
            return []
        friendslist = data.get("friendslist")
        friends = friendslist.get("friends", []) if isinstance(friendslist, dict) else []
        if not isinstance(friends, list):
            return []
        return [str(friend["steamid"]) for friend in friends if isinstance(friend, dict) and "steamid" in friend]

    async def get_currently_playing(self) -> tuple[dict[str, Any] | None, str | None]:
        players = await self.get_player_summaries()
        if not players:
            return None, None
        player = players[0]
        if "gameid" in player and "gameextrainfo" in player:
            appid = player["gameid"]
            game_data = {
                "appid": appid,
                "name": player["gameextrainfo"],
                "personastate": player.get("personastate", 0),
            }
            image_url = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/library_600x900.jpg"
            return game_data, image_url
        return None, None

    async def get_online_friends(self) -> list[dict[str, Any]]:
        friend_ids = await self.get_friend_ids()
        online: list[dict[str, Any]] = []
        for index in range(0, len(friend_ids), 100):
            for player in await self.get_player_summaries(friend_ids[index:index + 100]):
                state = player.get("personastate", 0)
                if isinstance(state, int) and state > 0 and "steamid" in player:
                    online.append(
                        {
                            "steamid": player["steamid"],
                            "personaname": player.get("personaname", "Unknown"),
                            "personastate": state,
                            "gameextrainfo": player.get("gameextrainfo"),
                            "gameid": player.get("gameid"),
                        }
                    )
        return online

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
        self._session = None
