"""Local playback telemetry."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import EntityCategory, UnitOfFrequency

from . import MusicPowerEntity
from .const import INPUTS

DESCRIPTIONS = (
    SensorEntityDescription(
        key="input",
        translation_key="input",
        device_class=SensorDeviceClass.ENUM,
        options=list(INPUTS),
    ),
    SensorEntityDescription(key="volume", translation_key="volume"),
    SensorEntityDescription(
        key="rate",
        translation_key="rate",
        device_class=SensorDeviceClass.FREQUENCY,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
    ),
    SensorEntityDescription(
        key="limit", translation_key="limit", entity_category=EntityCategory.DIAGNOSTIC
    ),
    SensorEntityDescription(
        key="led_mode",
        translation_key="led_mode",
        device_class=SensorDeviceClass.ENUM,
        options=[
            "idle",
            "airplay",
            "usb",
            "bridge",
            "standby",
            "muted",
            "warning",
            "fault",
        ],
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(MusicPowerSensor(entry.runtime_data, d) for d in DESCRIPTIONS)


class MusicPowerSensor(MusicPowerEntity, SensorEntity):
    def __init__(self, coordinator, description):
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        key = self.entity_description.key
        value = self.coordinator.data[key]
        if key == "input":
            return INPUTS[value]
        if key == "rate" and not self.coordinator.data["playing"]:
            return None
        return value
