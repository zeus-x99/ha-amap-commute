"""Editable local start and end times for a route's polling window."""

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.const import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import MIDNIGHT


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([
        UpdateTime(entry, "update_start", "自动更新开始时间"),
        UpdateTime(entry, "update_end", "自动更新结束时间"),
    ])


class UpdateTime(CoordinatorEntity, TimeEntity):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, entry, key, label):
        super().__init__(entry.runtime_data)
        self.key = key
        self._attr_name = f"{entry.title} {label}"
        self._attr_unique_id = f"{entry.entry_id}_{key}"

    @property
    def available(self):
        return True

    @property
    def native_value(self):
        return time.fromisoformat(self.coordinator.config_entry.data.get(self.key, MIDNIGHT))

    async def async_set_value(self, value):
        await self.coordinator.async_set_window_time(self.key, value)
