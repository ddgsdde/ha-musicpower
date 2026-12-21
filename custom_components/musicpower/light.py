"""Brightness controls for the OLED and the status indicator."""

from typing import ClassVar

from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity

from . import MusicPowerEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [MusicPowerLight(entry.runtime_data, k) for k in ("oled", "led")]
    )


class MusicPowerLight(MusicPowerEntity, LightEntity):
    _attr_supported_color_modes: ClassVar[set[ColorMode]] = {ColorMode.BRIGHTNESS}
    _attr_color_mode = ColorMode.BRIGHTNESS

    def __init__(self, coordinator, key):
        super().__init__(coordinator, key)
        self.key = self._attr_translation_key = key
        self.maximum = 255 if key == "oled" else 100

    @property
    def available(self):
        return super().available and (
            self.key == "led" or "awake" in self.coordinator.data
        )

    @property
    def is_on(self):
        d = self.coordinator.data
        return (
            d.get("awake")
            if self.key == "oled"
            else d["led_enabled"] and not d["night"] and d["led_brightness"] > 0
        )

    @property
    def brightness(self):
        return round(
            self.coordinator.data[self.key + "_brightness"] * 255 / self.maximum
        )

    async def async_turn_on(self, **kwargs):
        if kwargs.get(ATTR_BRIGHTNESS) == 0:
            await self.async_turn_off()
            return
        options = {}
        if ATTR_BRIGHTNESS in kwargs:
            options["brightness"] = max(
                1, round(kwargs[ATTR_BRIGHTNESS] * self.maximum / 255)
            )
        await self.coordinator.command(self.key, enabled=True, **options)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.command(self.key, enabled=False)
