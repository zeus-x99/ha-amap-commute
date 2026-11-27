"""Request current traffic for one commute."""

from homeassistant.components.button import ButtonEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([RefreshButton(entry)])


class RefreshButton(ButtonEntity):
    _attr_should_poll = False
    _attr_icon = "mdi:refresh"

    def __init__(self, entry):
        self.coordinator = entry.runtime_data
        self._attr_name = f"{entry.title} 立即刷新"
        self._attr_unique_id = f"{entry.entry_id}_refresh"
        self._attr_extra_state_attributes = {"amap_refresh_for": entry.entry_id}

    async def async_press(self):
        await self.coordinator.async_refresh_now()
