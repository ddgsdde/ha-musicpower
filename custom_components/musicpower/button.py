"""Restore the local light policy without changing stored preferences."""

from homeassistant.components.button import ButtonEntity

from . import MusicPowerEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([RestoreLights(entry.runtime_data, "lights_auto")])


class RestoreLights(MusicPowerEntity, ButtonEntity):
    _attr_translation_key = "lights_auto"

    async def async_press(self):
        await self.coordinator.command("lights_auto")
