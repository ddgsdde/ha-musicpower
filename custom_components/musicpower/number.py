"""Per-amplifier duration for future light commands."""

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.exceptions import ServiceValidationError

from . import MusicPowerEntity
from .const import DEFAULT_SECONDS, MAX_SECONDS, OVERRIDE_SECONDS


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([OverrideDuration(entry.runtime_data, OVERRIDE_SECONDS)])


class OverrideDuration(MusicPowerEntity, NumberEntity):
    """Save the default in the HA config entry, never in amplifier flash."""

    _attr_translation_key = OVERRIDE_SECONDS
    _attr_entity_category = EntityCategory.CONFIG
    _attr_device_class = NumberDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 1
    _attr_native_max_value = MAX_SECONDS
    _attr_native_step = 1

    @property
    def native_value(self):
        return self.coordinator.config_entry.options.get(
            OVERRIDE_SECONDS, DEFAULT_SECONDS
        )

    async def async_set_native_value(self, value):
        if not 1 <= value <= MAX_SECONDS or int(value) != value:
            raise ServiceValidationError("Use a whole number of seconds (1–3600)")
        entry = self.coordinator.config_entry
        self.hass.config_entries.async_update_entry(
            entry, options={**entry.options, OVERRIDE_SECONDS: int(value)}
        )
        self.async_write_ha_state()
