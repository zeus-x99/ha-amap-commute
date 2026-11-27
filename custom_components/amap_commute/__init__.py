"""Amap driving commute integration."""

import asyncio
import datetime as dt

from homeassistant.const import Platform
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_utc_time_change
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
import logging

from .route import DOMAIN, fetch_route, parse_stops

DEFAULT_REFRESH_MINUTES = 15
DEFAULT_ARRIVAL_TIME = "09:15:00"
MIDNIGHT = "00:00:00"

PLATFORMS = [Platform.SENSOR, Platform.SELECT, Platform.SWITCH, Platform.TIME, Platform.BUTTON]


def remember_validation(hass, key, stops, routes):
    # One-shot handoff between the config flow and entry setup; never persisted.
    cache = hass.data.setdefault(DOMAIN, {})
    lookup = (key, tuple(stops))
    cache[lookup] = routes

    def expire():
        if cache.get(lookup) is routes:
            cache.pop(lookup)

    hass.loop.call_later(60, expire)


class RouteCoordinator(DataUpdateCoordinator):
    selected_index = 0
    selection_fallback = False
    fetch_task = None
    manual_refresh = None
    _cancel_window_listener = None

    @callback
    def cancel_window_listener(self):
        if self._cancel_window_listener is not None:
            self._cancel_window_listener()
            self._cancel_window_listener = None

    @callback
    def configure_window(self):
        self.cancel_window_listener()
        data = self.config_entry.data
        self.window_start = dt.time.fromisoformat(data.get("update_start", MIDNIGHT))
        self.window_end = dt.time.fromisoformat(data.get("update_end", MIDNIGHT))
        if self.window_start != self.window_end:
            seconds = sorted({self.window_start.second, self.window_end.second})
            self._cancel_window_listener = async_track_utc_time_change(
                self.hass, self.async_sync_polling, second=seconds)

    async def async_set_window_time(self, key, value):
        entry = self.config_entry
        if dt.time.fromisoformat(entry.data.get(key, MIDNIGHT)) == value:
            return
        self.hass.config_entries.async_update_entry(entry, data={**entry.data, key: value.isoformat()})
        self.configure_window()
        self.async_update_listeners()
        await self.async_sync_polling()

    def in_update_window(self):
        start, end = self.window_start, self.window_end
        if start == end:
            return True
        now = dt_util.now().time()
        if start < end:
            return start <= now < end
        return now >= start or now < end

    def active_interval(self):
        if not self.config_entry.pref_disable_polling and self.in_update_window():
            return self.poll_interval
        return None

    async def async_set_polling(self, enabled):
        entry = self.config_entry
        if enabled == (not entry.pref_disable_polling):
            return
        self.hass.config_entries.async_update_entry(entry, pref_disable_polling=not enabled)
        self.async_update_listeners()
        await self.async_sync_polling()

    async def async_sync_polling(self, _now=None):
        interval = self.active_interval()
        if self.update_interval == interval:
            return
        self.update_interval = interval
        if interval is not None:
            self.async_update_listeners()
            await self.async_refresh()
        else:
            if self.fetch_task is not None and not (self.manual_refresh and not self.manual_refresh.done()):
                self.fetch_task.cancel()
            # HA cancels the pending timer and respects the entry's polling preference.
            self.async_set_updated_data(self.data)

    async def async_refresh_now(self):
        # Share work across dashboard clients and automatic refreshes for this entry.
        task = self.manual_refresh
        if task is None or task.done():
            task = self.fetch_task
            if task is None or task.cancelling():
                task = self.config_entry.async_create_background_task(
                    self.hass, self.async_refresh(), "Manual commute refresh", eager_start=False)
                self.manual_refresh = task
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            if asyncio.current_task().cancelling():
                raise
            raise HomeAssistantError("路线刷新已中断，请重试。") from None
        finally:
            if self.manual_refresh is task and task.done():
                self.manual_refresh = None
        if not self.last_update_success:
            raise HomeAssistantError("路线刷新失败，请稍后重试。") from self.last_exception

    def match_selection(self, routes):
        self.selected_index = 0
        self.selection_fallback = False
        pref = self.config_entry.options.get("preferred_plan")
        if not pref or pref["stops"] != self.stop_locations:
            return
        matches = []
        for index, plan in enumerate(routes.plans):
            if plan.fingerprint == pref["fingerprint"]:
                self.selected_index = index
                return
            if (all(plan.major_roads) and plan.major_roads == pref["roads"]
                    and all(abs(leg.meters - meters) <= max(50, meters * 0.03)
                            for leg, meters in zip(plan.legs, pref["meters"], strict=True))):
                matches.append(index)
        if len(matches) == 1:
            self.selected_index = matches[0]
        else:
            self.selection_fallback = True

    def select_plan(self, index):
        plan = self.data.plans[index]
        preference = {"fingerprint": plan.fingerprint, "roads": plan.major_roads,
                      "meters": [leg.meters for leg in plan.legs], "stops": self.stop_locations}
        entry = self.config_entry
        self.hass.config_entries.async_update_entry(entry, options={**entry.options, "preferred_plan": preference})
        self.selected_index = index
        self.selection_fallback = False
        self.async_update_listeners()

    @property
    def plan(self):
        return self.data.plans[self.selected_index]


async def async_setup_entry(hass, entry):
    registry = er.async_get(hass)
    for domain, suffix in (("image", "image"), ("sensor", "arrival_margin")):
        if entity_id := registry.async_get_entity_id(domain, DOMAIN, f"{entry.entry_id}_{suffix}"):
            registry.async_remove(entity_id)
    stops = parse_stops(entry.data["stops"])

    key = entry.data["api_key"]
    validated = hass.data.get(DOMAIN, {}).pop((key, tuple(stops)), None)

    async def update():
        if asyncio.current_task() is not coordinator.manual_refresh and coordinator.active_interval() is None:
            return coordinator.data
        task = hass.async_create_task(fetch_route(async_get_clientsession(hass), key, stops))
        coordinator.fetch_task = task
        try:
            routes = await task
        except asyncio.CancelledError:
            if asyncio.current_task().cancelling():
                raise
            return coordinator.data
        finally:
            coordinator.fetch_task = None
        coordinator.match_selection(routes)
        return routes

    coordinator = RouteCoordinator(
        hass, logging.getLogger(__name__), name=DOMAIN, config_entry=entry,
        update_method=update,
    )
    coordinator.poll_interval = dt.timedelta(minutes=entry.data.get("refresh_minutes", DEFAULT_REFRESH_MINUTES))
    coordinator.configure_window()
    entry.async_on_unload(coordinator.cancel_window_listener)
    coordinator.update_interval = coordinator.active_interval()
    coordinator.stop_locations = [location for _, location in stops]
    if validated is not None:
        coordinator.match_selection(validated)
        coordinator.async_set_updated_data(validated)
    elif coordinator.update_interval is not None:
        # Keep the switch accessible even when the initial request fails.
        await coordinator.async_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
