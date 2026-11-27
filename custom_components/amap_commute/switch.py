"""Control automatic Amap requests for one commute."""

from homeassistant.components.switch import SwitchEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([PollingSwitch(entry)])


class PollingSwitch(CoordinatorEntity, SwitchEntity):
    _attr_icon = "mdi:autorenew"

    def __init__(self, entry):
        super().__init__(entry.runtime_data)
        self._attr_name = f"{entry.title} 自动更新"
        self._attr_unique_id = f"{entry.entry_id}_auto_update"

    @property
    def extra_state_attributes(self):
        coord = self.coordinator
        attrs = {"amap_route_id": coord.config_entry.entry_id}
        if coord.window_start != coord.window_end:
            precision = "seconds" if coord.window_start.second or coord.window_end.second else "minutes"
            start = coord.window_start.isoformat(timespec=precision)
            end = coord.window_end.isoformat(timespec=precision)
            attrs.update(update_window=f"{start}–{end}", waiting_for_window=self.is_on and coord.update_interval is None)
        return attrs

    @property
    def available(self):
        return True

    @property
    def is_on(self):
        return not self.coordinator.config_entry.pref_disable_polling

    async def async_turn_on(self, **kwargs):
        await self.coordinator.async_set_polling(True)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.async_set_polling(False)
