"""Amplifier controls. Playback transport belongs to each upstream source."""

from typing import ClassVar

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerState,
)
from homeassistant.components.media_player import MediaPlayerEntityFeature as Feature

from . import MusicPowerEntity
from .const import MODES


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([MusicPowerPlayer(entry.runtime_data, "player")])


class MusicPowerPlayer(MusicPowerEntity, MediaPlayerEntity):
    _attr_name = None
    _attr_device_class = MediaPlayerDeviceClass.RECEIVER
    _attr_source_list: ClassVar[list[str]] = list(MODES)
    _attr_supported_features = (
        Feature.TURN_ON
        | Feature.TURN_OFF
        | Feature.SELECT_SOURCE
        | Feature.VOLUME_SET
        | Feature.VOLUME_STEP
        | Feature.VOLUME_MUTE
    )

    @property
    def extra_state_attributes(self):
        """Expose the same gain and selected input as the device's own UI."""
        data = self.coordinator.data
        return {
            "musicpower": True,
            "step_index": data["volume"],
            "volume_limit": data["limit"],
            "gain_db": data.get("volume_db"),
            "volume_display": "db" if data.get("volume_display") == 1 else "step",
            "active_input": MODES[data["input"]] if data["input"] else None,
            "input_mode": self.source,
            "sample_rate": data["rate"],
            "auto_standby": data["auto_standby"],
        }

    @property
    def icon(self):
        """Keep a recognizable speaker even in views without brand artwork."""
        if self.state == MediaPlayerState.OFF:
            return "mdi:power-sleep"
        if self.is_volume_muted:
            return "mdi:volume-off"
        if self.state == MediaPlayerState.PLAYING:
            return "mdi:speaker-play"
        return "mdi:speaker"

    @property
    def state(self):
        data = self.coordinator.data
        if data["standby"]:
            return MediaPlayerState.OFF
        return MediaPlayerState.PLAYING if data["playing"] else MediaPlayerState.IDLE

    @property
    def source(self):
        return MODES[self.coordinator.data["mode"]]

    @property
    def is_volume_muted(self):
        return self.coordinator.data["muted"]

    @property
    def volume_level(self):
        return self.coordinator.data["volume"] / 60

    @property
    def volume_step(self):
        return 1 / 60

    async def async_set_volume_level(self, volume):
        await self.coordinator.command(
            "volume", level=max(0, min(60, round(volume * 60)))
        )

    async def async_mute_volume(self, mute):
        await self.coordinator.command("mute", enabled=mute)

    async def async_select_source(self, source):
        await self.coordinator.command("source", mode=MODES.index(source))

    async def async_turn_on(self):
        await self.coordinator.command("standby", enabled=False)

    async def async_turn_off(self):
        await self.coordinator.command("standby", enabled=True)
