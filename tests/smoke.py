import asyncio
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

from homeassistant import config_entries, loader, setup
from homeassistant.components import frontend
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry,
    device_registry,
    entity_registry,
    issue_registry,
)


@patch("socket.if_nameindex", lambda: [(1, "eth0")])
async def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.symlink(os.path.abspath("custom_components"), tmp + "/custom_components")
        hass = HomeAssistant(tmp)
        hass.config.skip_pip = True
        loader.async_setup(hass)
        hass.config_entries = config_entries.ConfigEntries(hass, {})
        await hass.config_entries.async_initialize()
        await asyncio.gather(
            *(
                m.async_load(hass)
                for m in (
                    entity_registry,
                    device_registry,
                    area_registry,
                    issue_registry,
                )
                if hasattr(m, "async_load")
            )
        )
        await setup.async_setup_component(hass, "homeassistant", {})
        hass.config.components.add("frontend")
        hass.http = AsyncMock()
        manager = frontend.UrlManager(lambda *_: None, [])
        hass.data[frontend.DATA_EXTRA_MODULE_URL] = manager
        hass.config.components.update(["http","media_player"])
        flow = hass.config_entries.flow
        step = await flow.async_init("wakepulse", context={"source": "user"})
        step = await flow.async_configure(step["flow_id"], {})
        await hass.async_block_till_done()
        entry = step["result"]
        async def call(op, **data):
            return await hass.services.async_call("wakepulse", "alarms", {"op":op,**data}, blocking=True, return_response=True)
        item = dict(time="09:30", days=[], enabled=True, speaker="media_player.demo",
                    volume=40, fade=False, media="library://track/12",title="Demo",kind="music")
        assert hass.states.is_state("binary_sensor.wakepulse_alarm", "off")
        first = await call("save", revision=0, item=item)
        await hass.async_block_till_done()
        assert hass.states.is_state("binary_sensor.wakepulse_alarm", "on")
        await call("save",revision=1,item=dict(item, time="11:00"))
        assert await hass.config_entries.async_reload(entry.entry_id)
        stored = await call("list")
        assert len(stored["alarms"])==2
        key = next(iter(first["alarms"]))
        assert stored["alarms"][key]==first["alarms"][key]
        await call("remove", revision=2, id=key)
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_stop(force=True)

asyncio.run(main())
