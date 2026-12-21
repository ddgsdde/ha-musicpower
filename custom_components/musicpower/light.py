"""Timed OLED switch and RGB indicator, with expiry on the amplifier."""

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
)

from . import MusicPowerEntity
from .const import DEFAULT_SECONDS, OVERRIDE_SECONDS


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [MusicPowerLight(entry.runtime_data, k) for k in ("oled", "led")]
    )


class MusicPowerLight(MusicPowerEntity, LightEntity):
    def __init__(self, coordinator, key):
        super().__init__(coordinator, key)
        self.key = self._attr_translation_key = key
        mode = ColorMode.RGB if key == "led" else ColorMode.ONOFF
        self._attr_color_mode = mode
        self._attr_supported_color_modes = {mode}

    @property
    def available(self):
        data = self.coordinator.data
        return (
            super().available
            and "light_max_s" in data
            and ("led_rgb" if self.key == "led" else "awake") in data
        )

    @property
    def is_on(self):
        data = self.coordinator.data
        # The normal idle color can be black, and a timed override may be
        # visible during quiet hours. Use the LED driver's actual output.
        if self.key == "led":
            return bool(data.get("led_rgb"))
        return data.get("awake")

    @property
    def brightness(self):
        if self.key == "led":
            return round(self.coordinator.data["led_brightness"] * 255 / 100)
        return None

    @property
    def rgb_color(self):
        if self.key != "led":
            return None
        # Never feed calibrated, brightness-scaled output back into the picker.
        rgb = self.coordinator.data.get("led_color", 0)
        return (rgb >> 16, (rgb >> 8) & 255, rgb & 255)

    async def _set(self, enabled, **options):
        duration = self.coordinator.config_entry.options.get(
            OVERRIDE_SECONDS, DEFAULT_SECONDS
        )
        await self.coordinator.command(
            self.key, enabled=enabled, duration_s=duration, **options
        )

    async def async_turn_on(self, **kwargs):
        options = {}
        if self.key == "led":
            if ATTR_BRIGHTNESS in kwargs:
                if not kwargs[ATTR_BRIGHTNESS]:
                    await self.async_turn_off()
                    return
                options["brightness"] = max(
                    1, round(kwargs[ATTR_BRIGHTNESS] * 100 / 255)
                )
            if ATTR_RGB_COLOR in kwargs:
                red, green, blue = kwargs[ATTR_RGB_COLOR]
                if not (red or green or blue):
                    await self.async_turn_off()
                    return
                options["color"] = (red << 16) | (green << 8) | blue
        await self._set(True, **options)

    async def async_turn_off(self, **kwargs):
        await self._set(False)
