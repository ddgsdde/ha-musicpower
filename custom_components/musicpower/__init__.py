"""Local control of MusicPower amplifiers."""

import asyncio
import logging
from datetime import timedelta
from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import CannotConnect, Client, InvalidAuth, Rejected, WrongDevice
from .const import DOMAIN

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
CARD_URL = "/musicpower/musicpower-card.js"
CARD_VERSION = "1.2.0"
PLATFORMS = [
    Platform.MEDIA_PLAYER,
    Platform.LIGHT,
    Platform.NUMBER,
    Platform.BUTTON,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Bundle the card for the picker. Leave dashboard storage untouched."""
    if "frontend" in hass.config.components:
        from homeassistant.components import frontend

        path = Path(__file__).with_name("musicpower-card.js")
        await hass.http.async_register_static_paths(
            [StaticPathConfig(CARD_URL, str(path), False)]
        )
        frontend.add_extra_js_url(hass, f"{CARD_URL}?v={CARD_VERSION}")
    return True


class MusicPowerCoordinator(DataUpdateCoordinator[dict]):
    """One compact poll per amp, serialized with commands from all entities."""

    def __init__(self, hass, entry):
        super().__init__(
            hass,
            logging.getLogger(__name__),
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=5),
            always_update=False,
        )
        self.client = Client(
            async_get_clientsession(hass),
            entry.data[CONF_HOST],
            entry.data.get(CONF_PASSWORD, ""),
            entry.unique_id,
        )
        self.lock = asyncio.Lock()

    async def _async_update_data(self):
        async with self.lock:
            try:
                result = await self.client.read()
            except InvalidAuth as err:
                raise ConfigEntryAuthFailed from err
            except (CannotConnect, WrongDevice) as err:
                raise UpdateFailed(
                    "MusicPower unavailable or identity changed"
                ) from err
            if self.client.password and not self.client.protected:
                # A cleared Web password must not survive in the HA entry.
                entry = self.config_entry
                self.hass.config_entries.async_update_entry(
                    entry,
                    data={
                        key: value
                        for key, value in entry.data.items()
                        if key != CONF_PASSWORD
                    },
                )
                self.client.password = ""
            return result

    async def command(self, action, **args):
        async with self.lock:
            try:
                await self.client.write(action, **args)
            except InvalidAuth as err:
                self.config_entry.async_start_reauth(self.hass)
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="auth"
                ) from err
            except (CannotConnect, WrongDevice, Rejected) as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="command"
                ) from err
            # Let the independent LED, display and source tasks update their snapshots.
            await asyncio.sleep(
                0.25 if action in ("oled", "led", "lights_auto", "source") else 0.06
            )
        await self.async_refresh()


class MusicPowerEntity(CoordinatorEntity[MusicPowerCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        uid = coordinator.config_entry.unique_id
        self._attr_unique_id = f"{uid}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, uid)},
            connections={(CONNECTION_NETWORK_MAC, uid)},
            name=coordinator.data["name"],
            manufacturer="MusicPower",
            model="ESP32-S3",
            sw_version=coordinator.data["firmware"],
            configuration_url=str(coordinator.client.base),
        )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = MusicPowerCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
