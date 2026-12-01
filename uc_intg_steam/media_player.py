"""Steam media player entities."""

import logging
from typing import Any

from ucapi import StatusCodes, media_player
from ucapi_framework import MediaPlayerEntity

from uc_intg_steam.config import SteamConfig
from uc_intg_steam.device import FRIENDS_ENTITY_ID, NOW_PLAYING_ENTITY_ID, SteamDevice

_LOG = logging.getLogger(__name__)

STEAM_LOGO_URL = "https://store.steampowered.com/public/shared/images/header/logo_steam.svg"


class _SteamPlayer(MediaPlayerEntity):
    def __init__(self, entity_id: str, name: str, attributes: dict[Any, Any], device: SteamDevice) -> None:
        self._device = device
        super().__init__(
            entity_id,
            name,
            [media_player.Features.ON_OFF],
            attributes,
            device_class=media_player.DeviceClasses.RECEIVER,
            cmd_handler=self._handle_command,
        )
        self.subscribe_to_device(device)

    async def _handle_command(self, entity: Any, cmd_id: str, params: dict[str, Any] | None) -> StatusCodes:
        _LOG.info("Steam command received: %s", cmd_id)
        if cmd_id == media_player.Commands.ON:
            await self._device.refresh_now()
            return StatusCodes.OK
        if cmd_id in (media_player.Commands.OFF, media_player.Commands.PLAY_PAUSE):
            return StatusCodes.OK
        return StatusCodes.NOT_IMPLEMENTED


class SteamNowPlaying(_SteamPlayer):
    def __init__(self, device_config: SteamConfig, device: SteamDevice) -> None:
        super().__init__(
            NOW_PLAYING_ENTITY_ID,
            "Steam - Now Playing",
            {
                media_player.Attributes.STATE: media_player.States.ON,
                media_player.Attributes.MEDIA_TITLE: "Steam - Now Playing",
                media_player.Attributes.MEDIA_ARTIST: "No game detected",
                media_player.Attributes.MEDIA_ALBUM: "Steam",
                media_player.Attributes.MEDIA_IMAGE_URL: "",
            },
            device,
        )

    async def sync_state(self) -> None:
        if self._device.state == "UNAVAILABLE":
            self.update({media_player.Attributes.STATE: media_player.States.UNAVAILABLE})
            return
        game = self._device.game
        if game:
            self.update(
                {
                    media_player.Attributes.STATE: media_player.States.PLAYING,
                    media_player.Attributes.MEDIA_TITLE: "Steam - Now Playing",
                    media_player.Attributes.MEDIA_ARTIST: game["name"],
                    media_player.Attributes.MEDIA_ALBUM: "Playing on Steam",
                    media_player.Attributes.MEDIA_IMAGE_URL: game.get("image_url", ""),
                }
            )
        else:
            self.update(
                {
                    media_player.Attributes.STATE: media_player.States.OFF,
                    media_player.Attributes.MEDIA_TITLE: "Steam - Now Playing",
                    media_player.Attributes.MEDIA_ARTIST: "No game detected",
                    media_player.Attributes.MEDIA_ALBUM: "Steam",
                    media_player.Attributes.MEDIA_IMAGE_URL: "",
                }
            )


class SteamFriends(_SteamPlayer):
    def __init__(self, device_config: SteamConfig, device: SteamDevice) -> None:
        super().__init__(
            FRIENDS_ENTITY_ID,
            "Steam - Friends",
            {
                media_player.Attributes.STATE: media_player.States.ON,
                media_player.Attributes.MEDIA_TITLE: "Steam - Friends",
                media_player.Attributes.MEDIA_ARTIST: "Loading...",
                media_player.Attributes.MEDIA_ALBUM: "Fetching friends...",
                media_player.Attributes.MEDIA_IMAGE_URL: STEAM_LOGO_URL,
            },
            device,
        )

    async def sync_state(self) -> None:
        if self._device.state == "UNAVAILABLE":
            self.update({media_player.Attributes.STATE: media_player.States.UNAVAILABLE})
            return
        friends = self._device.friends
        if friends is None:
            self.update({media_player.Attributes.STATE: media_player.States.ON})
            return
        count = len(friends)
        self.update(
            {
                media_player.Attributes.STATE: media_player.States.PLAYING,
                media_player.Attributes.MEDIA_TITLE: "Steam - Friends",
                media_player.Attributes.MEDIA_ARTIST: f"{count} friends online",
                media_player.Attributes.MEDIA_ALBUM: f"Total: {count}",
                media_player.Attributes.MEDIA_IMAGE_URL: STEAM_LOGO_URL,
            }
        )
