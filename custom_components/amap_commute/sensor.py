from datetime import datetime, time, timedelta, timezone
from urllib.parse import urlencode

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import UnitOfLength, UnitOfTime
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import DEFAULT_ARRIVAL_TIME


def departure_advice(now, arrival_time, seconds):
    updated = dt_util.as_local(now)
    deadline = datetime.combine(updated.date(), time.fromisoformat(arrival_time), updated.tzinfo)
    eta = updated.astimezone(timezone.utc).replace(microsecond=0) + timedelta(seconds=seconds)
    margin_minutes = round((deadline.astimezone(timezone.utc) - eta).total_seconds() / 60, 2)
    if updated >= deadline:
        deadline += timedelta(days=1)
    # The target is strictly before the deadline, including for whole-minute trips.
    cutoff = deadline.astimezone(timezone.utc) - timedelta(seconds=seconds, microseconds=1)
    latest = dt_util.as_local(cutoff.replace(second=0, microsecond=0))
    return {
        "leave_at": latest.isoformat(), "arrive_by": deadline.isoformat(),
        "tomorrow": deadline.date() != updated.date(),
        "late": updated.astimezone(timezone.utc) > cutoff,
        "margin_minutes": margin_minutes, "duration_seconds": seconds,
    }


def traffic_distances(leg):
    distances = {}
    for section in leg.traffic:
        distances[section.status] = distances.get(section.status, 0) + section.meters
    missing = leg.meters - sum(distances.values())
    if missing > 0:
        distances["未知"] = distances.get("未知", 0) + missing
    return distances


def navigation_url(leg):
    start, end = leg.points[0], leg.points[-1]
    params = {"from": f"{start[0]},{start[1]},{leg.origin}",
              "to": f"{end[0]},{end[1]},{leg.destination}",
              "mode": "car", "coordinate": "gaode", "callnative": 0}
    return "https://uri.amap.com/navigation?" + urlencode(params)


METRICS = {
    "duration": ("通勤时间", SensorDeviceClass.DURATION, UnitOfTime.MINUTES),
    "distance": ("通勤距离", SensorDeviceClass.DISTANCE, UnitOfLength.KILOMETERS),
}


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([CommuteSensor(entry, metric) for metric in METRICS])


def plan_summary(plan):
    sections = [section for leg in plan.legs for section in leg.traffic]
    covered = sum(section.meters for section in sections if section.status != "未知")
    congested = sum(section.meters for section in sections if section.status in ("拥堵", "严重拥堵"))
    return {
        "number": plan.number, "recommended": plan.recommended,
        "minutes": round(plan.seconds / 60, 1), "km": round(plan.meters / 1000, 2),
        "tolls": plan.tolls, "congested_km": round(congested / 1000, 2) if covered else None,
        "unknown_km": round(max(0, plan.meters - covered) / 1000, 2),
        "roads": plan.roads,
    }


class CommuteSensor(CoordinatorEntity, SensorEntity):
    _unrecorded_attributes = frozenset({"legs", "plans", "updated_at", "departure"})
    def __init__(self, entry, metric):
        super().__init__(entry.runtime_data)
        self.metric = metric
        self.entry = entry
        self._attr_unique_id = f"{entry.entry_id}_{metric}"
        label, self._attr_device_class, self._attr_native_unit_of_measurement = METRICS[metric]
        self._attr_name = f"{entry.title} {label}"

    @property
    def native_value(self):
        if self.coordinator.data is None:
            return None
        if self.metric == "duration":
            return round(self.coordinator.plan.seconds / 60, 1)
        return round(self.coordinator.plan.meters / 1000, 2)

    @property
    def extra_state_attributes(self):
        if self.metric != "duration" or self.coordinator.data is None:
            return {}
        data = self.coordinator.data
        plan = self.coordinator.plan
        return {
            "amap_route_id": self.entry.entry_id, "route_name": self.entry.title,
            "departure": departure_advice(dt_util.utcnow(),
                                          self.entry.data.get("arrival_time", DEFAULT_ARRIVAL_TIME),
                                          plan.seconds),
            "updated_at": data.fetched_at, "selected_index": self.coordinator.selected_index,
            "selection_fallback": self.coordinator.selection_fallback,
            "chunked": data.chunked, "plans": [plan_summary(p) for p in data.plans],
            "total_km": round(plan.meters / 1000, 2),
            "legs": [
                {"origin": leg.origin, "destination": leg.destination,
                 "map_url": navigation_url(leg), "traffic_meters": traffic_distances(leg),
                 "minutes": round(leg.seconds / 60, 1), "km": round(leg.meters / 1000, 2),
                 "steps": leg.steps}
                for leg in plan.legs
            ],
        }
