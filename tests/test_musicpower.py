"""Run real Home Assistant flows and services against a local mock amplifier."""

import base64
from ipaddress import ip_address
from pathlib import Path

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from homeassistant import bootstrap, core, loader
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from custom_components.musicpower.api import Client, Rejected, WrongDevice, local_host

HOST = "192.168.20.45"
MAC = "02:00:00:00:00:01"
SECRET = "test-声:音"


class Amp:
    def __init__(self):
        self.password = ""
        self.auth = []
        self.writes = []
        self.state = {
            "success": True,
            "api": 1,
            "id": MAC,
            "name": "Desk",
            "firmware": "0.1.65",
            "light_max_s": 3600,
            "led_rgb": 0,
            "led_color": 0,
            "mode": 0,
            "input": 0,
            "rate": 0,
            "playing": False,
            "standby": False,
            "auto_standby": False,
            "volume": 16,
            "limit": 45,
            "muted": False,
            "night": False,
            "led_brightness": 10,
            "led_enabled": True,
            "led_manual": False,
            "led_mode": "idle",
            "oled_manual": False,
            "oled_brightness": 8,
            "awake": True,
        }

    async def handle(self, request):
        auth = request.headers.get("Authorization")
        self.auth.append(auth)
        if (
            self.password
            and auth
            != "Basic "
            + base64.b64encode(("musicpower:" + self.password).encode()).decode()
        ):
            return web.json_response(
                {"success": False},
                status=401,
                headers={
                    "WWW-Authenticate": 'Basic realm="MusicPower", charset="UTF-8"',
                    "X-MusicPower-ID": self.state["id"],
                },
            )
        if request.method == "GET":
            return web.json_response(self.state)
        body = await request.json()
        self.writes.append(body)
        assert body["id"] == self.state["id"]
        k = body["action"]
        if k == "volume":
            self.state[k] = body["level"]
        elif k == "source":
            self.state["mode"] = body["mode"]
        elif k in ("standby", "mute"):
            self.state["muted" if k == "mute" else "standby"] = body["enabled"]
        elif k in ("led", "oled"):
            self.state[k + "_manual"] = True
            self.state["awake" if k == "oled" else "led_enabled"] = body["enabled"]
            if "brightness" in body:
                self.state[k + "_brightness"] = body["brightness"]
            if k == "led":
                self.state["led_color"] = body.get("color", 0xFFFFFF)
                self.state["led_rgb"] = 0x110000 if body["enabled"] else 0
        elif k == "lights_auto":
            self.state["led_manual"] = self.state["oled_manual"] = False
        else:
            raise AssertionError(k)
        return web.json_response({"success": True})


@pytest.fixture
async def local_amp(monkeypatch):
    amp = Amp()
    app = web.Application()
    app.router.add_get("/api/musicpower/home", amp.handle)
    app.router.add_post("/api/musicpower/action", amp.handle)
    async with TestServer(app) as server:
        init = Client.__init__

        def point_at_server(self, *args, **kwargs):
            init(self, *args, **kwargs)
            self.base = server.make_url("/")

        monkeypatch.setattr(Client, "__init__", point_at_server)
        yield amp


@pytest.fixture
async def hass(tmp_path):
    (tmp_path / "custom_components").symlink_to(
        Path(__file__).resolve().parents[1] / "custom_components",
        target_is_directory=True,
    )
    instance = core.HomeAssistant(str(tmp_path))
    loader.async_setup(instance)
    instance.config.skip_pip = True
    config = {
        "http": {"server_host": ["127.0.0.1"], "server_port": 18774},
        "homeassistant": {
            "name": "Test",
            "time_zone": "UTC",
            "latitude": 0,
            "longitude": 0,
            "unit_system": "metric",
            "elevation": 0,
            "country": "US",
        },
    }
    try:
        assert await bootstrap.async_from_config_dict(config, instance)
        await instance.async_start()
        yield instance
    finally:
        await instance.async_stop(force=True)


def discovered(host=HOST):
    ip = ip_address(host)
    return ZeroconfServiceInfo(
        ip_address=ip,
        ip_addresses=[ip],
        port=80,
        hostname="desk.local.",
        type="_musicpower._tcp.local.",
        name="Desk._musicpower._tcp.local.",
        properties={"api": "1", "id": MAC},
    )


async def test_discovery_and_controls(hass, local_amp):
    flow = hass.config_entries.flow
    result = await flow.async_init(
        "musicpower", context={"source": "zeroconf"}, data=discovered()
    )
    assert result["step_id"] == "confirm"
    entry = (await flow.async_configure(result["flow_id"], {}))["result"]
    await hass.async_block_till_done()
    assert entry.state == ConfigEntryState.LOADED
    assert "password" not in entry.data
    assert not any(local_amp.auth) and not local_amp.writes
    ents = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert len(ents) == 13 and len({e.device_id for e in ents}) == 1
    player_id = next(e.entity_id for e in ents if e.domain == "media_player")
    assert hass.states.get(player_id).attributes["icon"] == "mdi:speaker"
    local_amp.state["playing"] = True
    await entry.runtime_data.async_refresh()
    assert hass.states.get(player_id).attributes["icon"] == "mdi:speaker-play"
    local_amp.state["playing"] = False

    async def call(key, service, **params):
        eid = next(
            e.entity_id
            for e in ents
            if e.translation_key == key and (key or e.domain == "media_player")
        )
        await hass.services.async_call(
            eid.split(".")[0], service, {"entity_id": eid, **params}, blocking=True
        )

    await call(None, "volume_set", volume_level=1.0)
    assert local_amp.state["volume"] == 45
    await call(None, "volume_down")
    assert local_amp.state["volume"] == 44
    await call(None, "volume_mute", is_volume_muted=True)
    assert entry.runtime_data.data["muted"]
    assert hass.states.get(player_id).attributes["icon"] == "mdi:volume-off"
    await call(None, "select_source", source="USB DAC")
    assert local_amp.state["mode"] == 2
    await call("led", "turn_on", brightness=128)
    assert local_amp.state["led_brightness"] == 50
    assert local_amp.writes[-1]["duration_s"] == 60
    await call("oled", "turn_off")
    assert not local_amp.state["awake"]
    await call("lights_auto", "press")
    assert not local_amp.state["led_manual"] and not local_amp.state["oled_manual"]
    await call(None, "turn_off")
    assert local_amp.state["standby"]
    assert hass.states.get(player_id).attributes["icon"] == "mdi:power-sleep"
    await call(None, "turn_on")
    assert not local_amp.state["standby"]
    moved = await flow.async_init(
        "musicpower", context={"source": "zeroconf"}, data=discovered("192.168.20.47")
    )
    assert (
        moved["reason"] == "already_configured"
        and entry.data["host"] == "192.168.20.47"
    )
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_auth_reset_and_identity(hass, local_amp):
    local_amp.password = SECRET
    flow = hass.config_entries.flow
    res = await flow.async_init(
        "musicpower", context={"source": "user"}, data={"host": HOST}
    )
    assert res["step_id"] == "password"
    r = await flow.async_configure(res["flow_id"], {"password": "incorrect"})
    assert r["errors"]["base"] == "invalid_auth"
    entry = (await flow.async_configure(res["flow_id"], {"password": SECRET}))["result"]
    await hass.async_block_till_done()
    assert entry.state == ConfigEntryState.LOADED and entry.data["password"] == SECRET
    local_amp.state["id"] = "02:00:00:00:00:02"
    local_amp.auth.clear()
    with pytest.raises(WrongDevice):
        await entry.runtime_data.client.write("mute", enabled=True)
    assert local_amp.auth == [None] and not local_amp.writes
    local_amp.state["id"] = MAC
    local_amp.password = ""
    await entry.runtime_data.async_refresh()
    assert not any(local_amp.auth) and "password" not in entry.data
    assert not entry.runtime_data.client.password
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    "host",
    [
        "http://example.org",
        "127.0.0.1",
        "8.8.8.8",
        "a.local/secret",
        "foo@bar.local",
        "0.0.0.0",
    ],
)
def test_invalid_host(host):
    with pytest.raises(ValueError):
        local_host(host)


async def test_protected_discovery_and_reauthentication(hass, local_amp):
    local_amp.password = SECRET
    flow = hass.config_entries.flow
    res = await flow.async_init(
        "musicpower", context={"source": "zeroconf"}, data=discovered()
    )
    assert res["step_id"] == "password"
    entry = (await flow.async_configure(res["flow_id"], {"password": SECRET}))["result"]
    await hass.async_block_till_done()
    assert entry.state == ConfigEntryState.LOADED
    await entry.runtime_data.command("volume", level=17)
    assert local_amp.state["volume"] == 17
    local_amp.password = "changed"
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    pending = [i for i in flow.async_progress() if i["context"]["source"] == "reauth"]
    assert len(pending) == 1
    result = await flow.async_configure(pending[0]["flow_id"], {"password": "changed"})
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert (
        entry.data["password"] == "changed" and entry.state == ConfigEntryState.LOADED
    )
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("theme", ["", "dark_"])
@pytest.mark.parametrize("scale", ["", "@2x"])
@pytest.mark.parametrize("kind", ["icon", "logo"])
def test_brand_images(theme, scale, kind):
    directory = (
        Path(__file__).resolve().parents[1] / "custom_components/musicpower/brand"
    )
    png = (directory / f"{theme}{kind}{scale}.png").read_bytes()
    assert png[:8] == bytes.fromhex("89504E470D0A1A0A")
    factor = 2 if scale else 1
    width, height = int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")
    if kind == "icon":
        assert width == height == 256 * factor
    else:
        assert width > height and height == 132 * factor


async def test_timed_lighting(hass, local_amp):
    local_amp.state.update(night=True, awake=False)
    result = await hass.config_entries.flow.async_init(
        "musicpower", context={"source": "user"}, data={"host": HOST}
    )
    entry = result["result"]
    await hass.async_block_till_done()
    ids = {
        entity.translation_key: entity.entity_id
        for entity in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
    }

    async def call(key, service, **params):
        eid = ids[key]
        await hass.services.async_call(
            eid.split(".")[0], service, {"entity_id": eid, **params}, blocking=True
        )

    def state(key):
        return hass.states.get(ids[key])

    assert state("led").state == "off"
    assert state("oled").attributes["supported_color_modes"] == ["onoff"]
    assert state("led").attributes["supported_color_modes"] == ["rgb"]
    assert int(state("override_seconds").state) == 60
    await call("oled", "turn_on")
    assert local_amp.writes[-1] == {
        "id": MAC,
        "action": "oled",
        "enabled": True,
        "duration_s": 60,
    }
    assert state("oled").state == "on" and "brightness" not in state("oled").attributes
    await call("override_seconds", "set_value", value=12)
    assert len(local_amp.writes) == 1
    assert int(state("override_seconds").state) == 12
    await call("led", "turn_on", brightness=51, rgb_color=[255, 0, 16])
    assert local_amp.writes[-1] == {
        "id": MAC,
        "action": "led",
        "enabled": True,
        "duration_s": 12,
        "brightness": 20,
        "color": 0xFF0010,
    }
    assert state("led").state == "on"
    assert tuple(state("led").attributes["rgb_color"]) == (255, 0, 16)
    assert state("led").attributes["brightness"] == 51
    await call("led", "turn_off")
    assert local_amp.writes[-1]["duration_s"] == 12
    assert state("led").state == "off"
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert int(state("override_seconds").state) == 12
    await call("oled", "turn_off")
    assert local_amp.writes[-1]["duration_s"] == 12
    local_amp.state.update(led_manual=False, oled_manual=False, awake=False)
    await entry.runtime_data.async_refresh()
    assert state("manual_lights").state == "off" and state("oled").state == "off"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_reject_unbounded_override_after_firmware_rollback(hass, local_amp):
    client = Client(async_get_clientsession(hass), HOST)
    for seconds in [0, 1.1, 3601, True]:
        with pytest.raises(Rejected):
            await client.write("led", enabled=True, duration_s=seconds)
    local_amp.state.pop("light_max_s")
    with pytest.raises(Rejected):
        await client.write("oled", enabled=False, duration_s=60)
    assert not local_amp.writes


async def test_card_state_and_gain(hass, local_amp):
    """Old firmware works in step mode. New readings come directly from the amp."""
    flow = hass.config_entries.flow
    result = await flow.async_init(
        "musicpower", context={"source": "zeroconf"}, data=discovered()
    )
    entry = (await flow.async_configure(result["flow_id"], {}))["result"]
    await hass.async_block_till_done()
    player = hass.states.async_entity_ids("media_player")[0]

    def attrs():
        return hass.states.get(player).attributes

    assert attrs()["musicpower"] and attrs()["volume_display"] == "step"
    assert attrs()["gain_db"] is None and attrs()["step_index"] == 16
    assert attrs()["volume_limit"] == 45
    local_amp.state.update(
        volume=8, volume_db=-60.5, volume_display=1, playing=True, input=3, rate=96000
    )
    await entry.runtime_data.async_refresh()
    assert attrs()["volume_display"] == "db" and attrs()["gain_db"] == -60.5
    assert attrs()["active_input"] == "R-Music" and attrs()["input_mode"] == "Auto"
    assert attrs()["sample_rate"] == 96000
    local_amp.state.update(playing=False, volume=0, volume_db=None, standby=True)
    await entry.runtime_data.async_refresh()
    assert attrs()["step_index"] == 0 and attrs()["gain_db"] is None
    assert hass.states.get(player).state == "off"
    assert not local_amp.writes
    for field, bad in (
        ("volume_db", True),
        ("volume_db", -104),
        ("volume_db", 1),
        ("volume_db", "0"),
        ("volume_display", 2),
    ):
        local_amp.state.update(volume_db=None, volume_display=1)
        local_amp.state[field] = bad
        with pytest.raises(WrongDevice):
            await entry.runtime_data.client.read()


async def test_card_registration(hass):
    """Exercise HA's module registry and the real static file route."""
    import json

    from homeassistant.components import frontend

    from custom_components.musicpower import CARD_URL, CARD_VERSION, async_setup

    hass.config.components.add("frontend")
    registry = frontend.UrlManager(lambda *args: None, [])
    hass.data[frontend.DATA_EXTRA_MODULE_URL] = registry
    try:
        assert await async_setup(hass, {})
        url = f"{CARD_URL}?v={CARD_VERSION}"
        assert url in registry.urls
        folder = Path(__file__).resolve().parents[1] / "custom_components/musicpower"
        assert (
            json.loads((folder / "manifest.json").read_text())["version"]
            == CARD_VERSION
        )
        session = async_get_clientsession(hass)
        async with session.get("http://127.0.0.1:18774" + url) as res:
            assert res.status == 200
            assert await res.read() == (folder / "musicpower-card.js").read_bytes()
    finally:
        hass.config.components.remove("frontend")
