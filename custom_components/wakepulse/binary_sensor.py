"""Publish only the shared armed state."""
from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([AlarmActive(entry)])


class AlarmActive(BinarySensorEntity):
    _attr_name = "WakePulse Alarm"
    _attr_should_poll = False
    _attr_icon = "mdi:alarm"

    def __init__(self, entry):
        self._attr_unique_id = entry.entry_id + "_alarm"
        self.data = entry.runtime_data

    @property
    def is_on(self):
        return any(a["enabled"] and a["next"] for a in self.data["alarms"].values())

    async def async_added_to_hass(self):
        self.async_on_remove(async_dispatcher_connect(
            self.hass, "wakepulse_changed", self._changed
        ))

    @callback
    def _changed(self):
        self.async_write_ha_state()
