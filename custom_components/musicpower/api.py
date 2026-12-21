"""MusicPower local API. Only send a password after a matching challenge."""

import asyncio
import base64
import json
import re
from ipaddress import IPv4Address
from typing import Any

from aiohttp import ClientError, ClientSession
from yarl import URL


class CannotConnect(Exception):
    """The API is unreachable."""


class WrongDevice(Exception):
    """Wrong identity or incompatible API."""


class InvalidAuth(Exception):
    """The device needs the current Web password."""


class Rejected(Exception):
    """The firmware refused a command."""


def local_host(value: str) -> str:
    """Accept a LAN address, never arbitrary URLs or embedded credentials."""
    host = value.strip().lower().removesuffix(".")
    if re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.local", host):
        return host
    ip = IPv4Address(host)
    if (
        not (ip.is_private or ip.is_link_local)
        or ip.is_unspecified
        or ip.is_loopback
        or ip.is_reserved
    ):
        raise ValueError
    return str(ip)


def device_id(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"(?:[\da-fA-F]{2}:){5}[\da-fA-F]{2}", value
    ):
        raise WrongDevice
    return value.lower()


class Client:
    """Single device client with a session shared by Home Assistant."""

    def __init__(
        self,
        session: ClientSession,
        host: str,
        password: str = "",
        expected: str | None = None,
    ) -> None:
        self.session = session
        self.base = URL.build(scheme="http", host=local_host(host))
        self.expected = device_id(expected) if expected else None
        self.password = password
        self.protected = False

    async def _request(self, command: dict | None, auth: bool) -> dict[str, Any]:
        path = "action" if command else "home"
        headers = {}
        if auth:
            value = base64.b64encode(("musicpower:" + self.password).encode()).decode()
            headers["Authorization"] = f"Basic {value}"
        try:
            async with (
                asyncio.timeout(4),
                self.session.request(
                    "POST" if command else "GET",
                    self.base / "api" / "musicpower" / path,
                    headers=headers,
                    json=command,
                    allow_redirects=False,
                ) as resp,
            ):
                if resp.status == 401:
                    if command is None:
                        found = device_id(resp.headers.get("X-MusicPower-ID"))
                        if self.expected and found != self.expected:
                            raise WrongDevice
                        if 'realm="MusicPower"' not in resp.headers.get(
                            "WWW-Authenticate", ""
                        ):
                            raise WrongDevice
                        self.expected = found
                    raise InvalidAuth
                if resp.status >= 500:
                    raise CannotConnect
                if resp.status != 200 or resp.content_type != "application/json":
                    raise WrongDevice
                raw = bytearray()
                async for chunk in resp.content.iter_chunked(1024):
                    raw.extend(chunk)
                    if len(raw) > 4096:
                        raise WrongDevice
                data = json.loads(raw)
        except (TimeoutError, ClientError, OSError) as err:
            raise CannotConnect from err
        except (ValueError, RecursionError) as err:
            raise WrongDevice from err
        if not isinstance(data, dict) or data.get("success") is not True:
            raise Rejected if command else WrongDevice
        return data

    async def read(self) -> dict[str, Any]:
        """Check identity first, including after DHCP moves or a factory reset."""
        try:
            data = await self._request(None, False)
        except InvalidAuth:
            if (
                not self.password
                or len(self.password.encode()) > 64
                or "\0" in self.password
            ):
                raise
            data = await self._request(None, True)
            self.protected = True
        else:
            self.protected = False
        found = device_id(data.get("id"))
        if self.expected and found != self.expected:
            raise WrongDevice
        if data.get("api") != 1 or not all(
            isinstance(data.get(k), str) and data[k]
            for k in ("name", "firmware", "led_mode")
        ):
            raise WrongDevice
        for key, maximum in {
            "mode": 3,
            "input": 3,
            "volume": 60,
            "limit": 60,
            "rate": 384000,
            "oled_brightness": 255,
            "led_brightness": 100,
        }.items():
            if type(data.get(key)) is not int or not 0 <= data[key] <= maximum:
                raise WrongDevice
        for key in (
            "standby",
            "auto_standby",
            "muted",
            "playing",
            "night",
            "led_enabled",
            "led_manual",
            "oled_manual",
        ):
            if type(data.get(key)) is not bool:
                raise WrongDevice
        # Legacy firmware has neither field. Never infer gain from a percentage.
        gain = data.get("volume_db")
        if gain is not None and (
            type(gain) not in (int, float) or not -103 <= gain <= 0
        ):
            raise WrongDevice
        display = data.get("volume_display", 0)
        if type(display) is not int or display not in (0, 1):
            raise WrongDevice
        if "light_max_s" in data:
            for key, low, high in (
                ("light_max_s", 1, 86400),
                ("led_color", 0, 0xFFFFFF),
                ("led_rgb", 0, 0xFFFFFF),
            ):
                if key == "led_rgb" and key not in data:
                    continue
                if type(data.get(key)) is not int or not low <= data[key] <= high:
                    raise WrongDevice
        if "awake" in data and type(data["awake"]) is not bool:
            raise WrongDevice
        self.expected = found
        return data

    async def write(self, action: str, **args: Any) -> None:
        # Recheck before an actuation. Never retry an ambiguous POST.
        state = await self.read()
        if action in ("oled", "led"):
            # An old firmware would silently ignore the deadline and leave the
            # light on indefinitely. Recheck support even after an OTA rollback.
            seconds = args.get("duration_s")
            if type(seconds) is not int or not 1 <= seconds <= state.get(
                "light_max_s", 0
            ):
                raise Rejected
        if action == "volume":
            args["level"] = min(state["limit"], args["level"])
        await self._request(
            {"action": action, "id": state["id"], **args}, self.protected
        )
