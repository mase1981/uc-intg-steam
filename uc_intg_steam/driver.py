"""Steam integration driver."""

from ucapi_framework import BaseIntegrationDriver

from uc_intg_steam.config import STEAM_DEVICE_ID, SteamConfig
from uc_intg_steam.device import FRIENDS_ENTITY_ID, NOW_PLAYING_ENTITY_ID, SteamDevice
from uc_intg_steam.media_player import SteamFriends, SteamNowPlaying

_ENTITY_IDS = (NOW_PLAYING_ENTITY_ID, FRIENDS_ENTITY_ID)


class SteamDriver(BaseIntegrationDriver[SteamDevice, SteamConfig]):
    def __init__(self) -> None:
        super().__init__(
            device_class=SteamDevice,
            entity_classes=[SteamNowPlaying, SteamFriends],
            driver_id="uc-intg-steam",
        )

    def device_from_entity_id(self, entity_id: str) -> str | None:
        if entity_id in _ENTITY_IDS:
            return STEAM_DEVICE_ID
        return super().device_from_entity_id(entity_id)

    def entity_type_from_entity_id(self, entity_id: str) -> str | None:
        if entity_id in _ENTITY_IDS:
            return "media_player"
        return super().entity_type_from_entity_id(entity_id)

    def sub_device_from_entity_id(self, entity_id: str) -> str | None:
        if entity_id in _ENTITY_IDS:
            return None
        return super().sub_device_from_entity_id(entity_id)
