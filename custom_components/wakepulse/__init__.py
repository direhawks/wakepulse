"""WakePulse shared alarms."""
import asyncio
import logging
from pathlib import Path
from uuid import uuid4

import voluptuous as vol
from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util

from .schedule import upcoming

DOMAIN = "wakepulse"
_LOG = logging.getLogger(__name__)
ITEM = vol.Schema({
    vol.Required("time"): vol.Match(r"^(?:[01]\d|2[0-3]):[0-5]\d$"),
    vol.Required("days"): vol.All([vol.All(int, vol.Range(min=0, max=6))], vol.Length(max=7)),
    vol.Required("enabled"): bool,
    vol.Required("speaker"): vol.All(cv.entity_id, vol.Match(r"^media_player\.")),
    vol.Required("volume"): vol.All(int, vol.Range(min=1, max=100)),
    vol.Required("fade"): bool,
    vol.Required("media"): vol.All(str, vol.Length(min=1, max=2048)),
    vol.Required("title"): vol.All(str, vol.Length(max=256)),
    vol.Required("kind"): vol.In(["music", "playlist", "track", "audio"]),
})
SCHEMA = vol.Schema({
    vol.Required("op"): vol.In(["list", "save", "remove", "test"]),
    vol.Optional("revision"): int,
    vol.Optional("id"): str,
    vol.Optional("item"): ITEM,
})


async def async_setup(hass, config):
    version = (await async_get_integration(hass, DOMAIN)).version
    url = f"/wakepulse/wakepulse-{version}.js"
    await hass.http.async_register_static_paths([
        StaticPathConfig(url, str(Path(__file__).with_name("wakepulse.js")), False)
    ])
    frontend.add_extra_js_url(hass, url)
    return True


async def async_setup_entry(hass, entry):
    store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
    state = await store.async_load() or {"revision": 0, "alarms": {}}
    lock = asyncio.Lock()
    playing = {}
    entry.runtime_data = state

    async def commit(alarms):
        updated = {"revision": state["revision"] + 1, "alarms": alarms}
        await store.async_save(updated)
        state.update(updated)
        async_dispatcher_send(hass, "wakepulse_changed")

    async def play(item, context=None, preview=False):
        speaker = item["speaker"]
        token = playing[speaker] = object()

        async def send(action, **data):
            await hass.services.async_call("media_player", action,
                {"entity_id": speaker, **data}, blocking=True, context=context)

        level = item["volume"] / 100
        fade = item["fade"] and not preview
        await send("volume_set", volume_level=level / 10 if fade else level)
        await send("play_media", media_content_id=item["media"],
                   media_content_type=item["kind"])
        if fade:
            for step in range(2, 11):
                await asyncio.sleep(5)
                player = hass.states.get(speaker)
                if playing.get(speaker) is not token or not player or player.state != "playing":
                    return
                await send("volume_set", volume_level=level * step / 10)

    async def handle(call):
        data = call.data
        if call.context.user_id:
            user = await hass.auth.async_get_user(call.context.user_id)
            if not user or not user.is_admin:
                raise HomeAssistantError("WakePulse requires administrator access")
        op = data["op"]
        if op == "test":
            await play(data["item"], call.context, True)
            return {"ok": True}
        async with lock:
            if op == "list":
                return dict(state)
            if data.get("revision") != state["revision"]:
                raise HomeAssistantError("Reload WakePulse")
            alarms = dict(state["alarms"])
            key = data.get("id")
            if key is not None and key not in alarms:
                raise HomeAssistantError("Unknown alarm")
            if op == "remove":
                if not key:
                    raise HomeAssistantError("Missing id")
                del alarms[key]
            else:
                item = dict(data["item"])
                now = dt_util.now()
                item["next"] = upcoming(item, now)
                old = alarms.get(key, {})
                if old.get("next") and old["next"] > now.timestamp() and all(
                    old[k] == item[k] for k in ("enabled", "time", "days")
                ):
                    item["next"] = old["next"]
                alarms[key or uuid4().hex] = item
            await commit(alarms)
            return dict(state)

    async def ring(item):
        try:
            await play(item)
        except Exception:
            _LOG.exception("WakePulse playback failed on %s", item["speaker"])

    async def tick(_):
        async with lock:
            now = dt_util.now()
            alarms = dict(state["alarms"])
            due = []
            changed = False
            for key, item in alarms.items():
                target = item["next"]
                if not target or target > now.timestamp():
                    continue
                changed = True
                if now.timestamp() - target < 60:
                    due.append(item)
                updated = dict(item, enabled=bool(item["days"]))
                updated["next"] = upcoming(updated, now)
                alarms[key] = updated
            if changed:
                await commit(alarms)
            for item in due:
                entry.async_create_background_task(hass, ring(item), "WakePulse playback")

    await tick(None)
    await hass.config_entries.async_forward_entry_setups(entry, ["binary_sensor"])
    hass.services.async_register(DOMAIN, "alarms", handle, schema=SCHEMA,
                                 supports_response=SupportsResponse.ONLY)
    entry.async_on_unload(async_track_time_change(hass, tick, second=0))
    return True


async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, ["binary_sensor"]):
        return False
    hass.services.async_remove(DOMAIN, "alarms")
    return True


async def async_remove_entry(hass, entry):
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
