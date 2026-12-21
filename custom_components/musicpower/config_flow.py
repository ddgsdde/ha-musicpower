"""Discover MusicPower devices and collect credentials only when needed."""

import voluptuous as vol
from homeassistant.config_entries import SOURCE_REAUTH, SOURCE_RECONFIGURE, ConfigFlow
from homeassistant.const import CONF_HOST, CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .api import CannotConnect, Client, InvalidAuth, WrongDevice, device_id, local_host
from .const import DOMAIN


class MusicPowerFlow(ConfigFlow, domain=DOMAIN):
    """Identify entries by the station MAC, even after a DHCP change."""

    VERSION = 1
    _host: str
    _expected: str | None = None

    def _client(self, password=""):
        return Client(
            async_get_clientsession(self.hass), self._host, password, self._expected
        )

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo):
        try:
            self._host = local_host(discovery_info.host)
            self._expected = device_id(discovery_info.properties.get("id"))
            if discovery_info.port != 80 or discovery_info.properties.get("api") != "1":
                raise WrongDevice
            client = self._client()
            try:
                info = await client.read()
                title = info["name"]
                locked = False
            except InvalidAuth:
                title = discovery_info.name.split("._musicpower.")[0]
                locked = True
        except WrongDevice, ValueError:
            return self.async_abort(reason="wrong_device")
        except CannotConnect:
            return self.async_abort(reason="cannot_connect")
        await self.async_set_unique_id(self._expected)
        self._abort_if_unique_id_configured(updates={CONF_HOST: self._host})
        self.context["title_placeholders"] = {"name": title, "host": self._host}
        if locked:
            return await self.async_step_password()
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        if user_input is not None:
            return await self._connect()
        self._set_confirm_only()
        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema({}),
            description_placeholders={"host": self._host},
        )

    async def async_step_user(self, user_input=None):
        return await self._address("user", user_input)

    async def async_step_reconfigure(self, user_input=None):
        entry = self._get_reconfigure_entry()
        self._expected = entry.unique_id
        return await self._address("reconfigure", user_input, entry.data[CONF_HOST])

    async def _address(self, step, user_input, default=None):
        errors = {}
        if user_input is not None:
            try:
                self._host = local_host(user_input[CONF_HOST])
            except ValueError:
                errors[CONF_HOST] = "invalid_host"
            else:
                return await self._connect()
        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_HOST,
                        description={"suggested_value": default} if default else {},
                    ): str
                }
            ),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data):
        self._host = entry_data[CONF_HOST]
        self._expected = self._get_reauth_entry().unique_id
        return await self.async_step_password()

    async def async_step_password(self, user_input=None):
        if user_input is not None:
            return await self._connect(user_input.get(CONF_PASSWORD, ""))
        return self._password_form({})

    def _password_form(self, errors):
        return self.async_show_form(
            step_id="password",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_PASSWORD): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    )
                }
            ),
            errors=errors,
            description_placeholders={"host": self._host},
        )

    async def _connect(self, password=None):
        client = self._client(password or "")
        try:
            info = await client.read()
        except InvalidAuth:
            self._expected = client.expected
            return self._password_form(
                {"base": "invalid_auth"} if password is not None else {}
            )
        except (CannotConnect, WrongDevice) as err:
            reason = (
                "cannot_connect" if isinstance(err, CannotConnect) else "wrong_device"
            )
            if password is not None:
                return self._password_form({"base": reason})
            if self.source in ("user", SOURCE_RECONFIGURE):
                return self.async_show_form(
                    step_id=self.source,
                    data_schema=vol.Schema(
                        {
                            vol.Required(
                                CONF_HOST, description={"suggested_value": self._host}
                            ): str
                        }
                    ),
                    errors={"base": reason},
                )
            return self.async_abort(reason=reason)
        data = {CONF_HOST: self._host}
        if client.protected:
            data[CONF_PASSWORD] = password
        await self.async_set_unique_id(client.expected)
        if self.source in (SOURCE_REAUTH, SOURCE_RECONFIGURE):
            self._abort_if_unique_id_mismatch(reason="wrong_device")
            entry = (
                self._get_reauth_entry()
                if self.source == SOURCE_REAUTH
                else self._get_reconfigure_entry()
            )
            return self.async_update_reload_and_abort(entry, data=data)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=info["name"], data=data)
