from homeassistant.components.select import SelectEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([PlanSelect(entry)])


class PlanSelect(CoordinatorEntity, SelectEntity):
    def __init__(self, entry):
        super().__init__(entry.runtime_data)
        self._attr_name = f"{entry.title} 路线方案"
        self._attr_unique_id = f"{entry.entry_id}_plan"
        self._attr_extra_state_attributes = {"amap_route_id": entry.entry_id}

    @property
    def options(self):
        if self.coordinator.data is None:
            return []
        return [f"方案 {plan.number}" for plan in self.coordinator.data.plans]

    @property
    def current_option(self):
        if self.coordinator.data is None:
            return None
        return self.options[self.coordinator.selected_index]

    async def async_select_option(self, option):
        index = self.options.index(option)
        self.coordinator.select_plan(index)
