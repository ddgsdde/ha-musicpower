"""Diagnostic flags from the firmware."""

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import EntityCategory

from . import MusicPowerEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        MusicPowerFlag(entry.runtime_data, k)
        for k in ("night", "auto_standby", "manual_lights")
    )


class MusicPowerFlag(MusicPowerEntity, BinarySensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, key):
        super().__init__(coordinator, key)
        self.key = self._attr_translation_key = key

    @property
    def is_on(self):
        data = self.coordinator.data
        if self.key == "manual_lights":
            return data["led_manual"] or data["oled_manual"]
        return data[self.key]
