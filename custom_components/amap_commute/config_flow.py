"""Build an ordered itinerary from Amap place search or GCJ-02 coordinates."""

import asyncio

import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import NumberSelector, SelectSelector, TextSelector, TextSelectorConfig, TextSelectorType, TimeSelector
from homeassistant.helpers.update_coordinator import UpdateFailed

from . import DEFAULT_ARRIVAL_TIME, DEFAULT_REFRESH_MINUTES, MIDNIGHT, remember_validation
from .route import DOMAIN, AmapError, coordinate, fetch_route, parse_stops


async def search_places(session, key, keyword, city):
    params = {"key": key, "keywords": keyword, "page_size": 10}
    if city:
        params.update(region=city, city_limit="true")
    try:
        for attempt in range(2):
            async with session.get("https://restapi.amap.com/v5/place/text", params=params,
                                   timeout=aiohttp.ClientTimeout(total=12), raise_for_status=True) as response:
                data = await response.json()
            if data.get("infocode") != "10021" or attempt:
                break
            await asyncio.sleep(1.1)
        if data["status"] != "1":
            raise AmapError(str(data.get("infocode", "unknown")))
        results = []
        for poi in data.get("pois") or []:
            try:
                lon, lat = coordinate(poi["location"])
                name = " ".join(poi["name"].split())
            except (ValueError, KeyError, AttributeError, TypeError):
                continue
            if not name:
                continue
            location = f"{lon:.6f},{lat:.6f}"
            address = [poi.get(k) for k in ("cityname", "adname", "address")]
            label = " · ".join([name, *(v for v in address if isinstance(v, str) and v), location])
            results.append((name, location, label))
        return results
    except (aiohttp.ClientError, asyncio.TimeoutError, KeyError, TypeError, ValueError):
        raise UpdateFailed("Amap place search failed") from None


class CommuteFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self):
        self.entry = None
        self.draft = {}
        self.stops = []
        self.city = ""
        self.keyword = ""
        self.results = []

    async def async_step_user(self, user_input=None):
        return await self._settings("user", user_input)

    async def async_step_reconfigure(self, user_input=None):
        if self.entry is None:
            self.entry = self._get_reconfigure_entry()
            self.draft = dict(self.entry.data)
            self.stops = parse_stops(self.draft["stops"])
            self.city = self.draft.get("search_city", "")
        return await self._settings("reconfigure", user_input)

    async def async_step_settings(self, user_input=None):
        return await self._settings("settings", user_input)

    async def _settings(self, step, values):
        errors = {}
        interval = self.draft.get("refresh_minutes", DEFAULT_REFRESH_MINUTES)
        if values is not None:
            name, key = values["name"].strip(), values["api_key"].strip()
            if not name:
                errors["name"] = "invalid_name"
            if not key:
                errors["api_key"] = "empty_key"
            minutes = values["refresh_minutes"]
            if not float(minutes).is_integer():
                errors["refresh_minutes"] = "whole_minutes"
            if not errors:
                self.draft.update(name=name, api_key=key, refresh_minutes=int(minutes),
                                  arrival_time=values["arrival_time"],
                                  update_start=cv.time(values["update_start"]).isoformat(),
                                  update_end=cv.time(values["update_end"]).isoformat())
                return await self.async_step_itinerary()
        schema = vol.Schema({
            vol.Required("name"): str,
            vol.Required("api_key"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
            vol.Required("arrival_time", default=self.draft.get("arrival_time", DEFAULT_ARRIVAL_TIME)): TimeSelector(),
            vol.Required("refresh_minutes", default=interval): NumberSelector({
                "min": 1, "max": 1440, "step": 1, "mode": "box",
            }),
            vol.Required("update_start", default=self.draft.get("update_start", MIDNIGHT)): TimeSelector(),
            vol.Required("update_end", default=self.draft.get("update_end", MIDNIGHT)): TimeSelector(),
        })
        return self.async_show_form(step_id=step, errors=errors, data_schema=
                                    self.add_suggested_values_to_schema(schema, values or self.draft))

    async def async_step_itinerary(self, user_input=None):
        options = ["search", "edit", "settings"]
        if len(self.stops) >= 2:
            options.insert(1, "save")
        return self.async_show_menu(
            step_id="itinerary", menu_options=options,
            description_placeholders={"route": " → ".join(name for name, _ in self.stops) or "—"},
        )

    async def async_step_search(self, user_input=None):
        errors = {}
        code = ""
        if user_input is not None:
            keyword = user_input.get("keyword", "").strip()
            city = user_input.get("city", "").strip()
            changed = (keyword, city) != (self.keyword, self.city)
            self.keyword, self.city = keyword, city
            if not keyword:
                self.results = []
                return await self.async_step_itinerary()
            place = user_input.get("place")
            if not changed and place is not None and self.results:
                name, location, _ = self.results[int(place)]
                target = user_input.get("target")
                stops = self.stops.copy()
                if not stops or target == "append":
                    stops.append((name, location))
                elif target is None:
                    errors["target"] = "choose_target"
                else:
                    stops[int(target)] = (name, location)
                if any(a[1] == b[1] for a, b in zip(stops, stops[1:])):
                    errors["place"] = "duplicate_stop"
                if not errors:
                    self.stops = stops
                    self.keyword = ""
                    self.results = []
                    return await self.async_step_itinerary()
            else:
                self.results = []
                try:
                    self.results = await search_places(async_get_clientsession(self.hass),
                                                       self.draft["api_key"], keyword, city)
                except AmapError as err:
                    errors["base"], code = "amap_error", err.code
                except UpdateFailed:
                    errors["base"] = "search_failed"
                else:
                    if not self.results:
                        errors["keyword"] = "no_places"
        fields = {vol.Optional("keyword"): str, vol.Optional("city"): str}
        defaults = {"keyword": self.keyword, "city": self.city}
        if self.results:
            choices = [{"value": str(i), "label": item[2]} for i, item in enumerate(self.results)]
            fields[vol.Optional("place")] = SelectSelector({"options": choices, "mode": "list"})
            if self.stops:
                targets = [{"value": "append", "label": "append"}]
                targets.extend({"value": str(i), "label": f"{i + 1}. {name}"}
                               for i, (name, _) in enumerate(self.stops))
                fields[vol.Optional("target")] = SelectSelector({
                    "options": targets, "translation_key": "stop_target", "mode": "dropdown",
                })
            if errors and user_input:
                defaults.update({k: user_input[k] for k in ("place", "target") if k in user_input})
        return self.async_show_form(
            step_id="search", errors=errors,
            description_placeholders={"code": code, "route": " → ".join(n for n, _ in self.stops) or "—"},
            data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), defaults),
        )

    async def async_step_edit(self, user_input=None):
        text = "\n".join(f"{name}|{location}" for name, location in self.stops)
        errors = {}
        if user_input is not None:
            text = user_input.get("stops", "")
            try:
                self.stops = parse_stops(text, minimum=0)
            except ValueError:
                errors["stops"] = "invalid_stops"
            else:
                return await self.async_step_itinerary()
        schema = vol.Schema({vol.Optional("stops"): TextSelector(TextSelectorConfig(multiline=True))})
        return self.async_show_form(step_id="edit", errors=errors, data_schema=
                                    self.add_suggested_values_to_schema(schema, {"stops": text}))

    async def async_step_save(self, user_input=None):
        if user_input is not None:
            return await self.async_step_itinerary()
        code = ""
        try:
            if (not self.entry or self.entry.data["api_key"] != self.draft["api_key"]
                    or parse_stops(self.entry.data["stops"]) != self.stops):
                key = self.draft["api_key"]
                routes = await fetch_route(async_get_clientsession(self.hass), key, self.stops)
                remember_validation(self.hass, key, self.stops, routes)
        except AmapError as err:
            error, code = "amap_error", err.code
        except UpdateFailed:
            error = "cannot_connect"
        else:
            data = {**self.draft, "search_city": self.city,
                    "stops": "\n".join(f"{name}|{loc}" for name, loc in self.stops)}
            if self.entry:
                return self.async_update_reload_and_abort(self.entry, data=data, title=data["name"])
            return self.async_create_entry(title=data["name"], data=data)
        return self.async_show_form(step_id="save", data_schema=vol.Schema({}), errors={"base": error},
                                    description_placeholders={"code": code})
