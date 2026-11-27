"""Ordered driving legs from the Amap Web Service API."""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import cached_property
from hashlib import sha256

import aiohttp

from homeassistant.helpers.update_coordinator import UpdateFailed

DOMAIN = "amap_commute"
TRAFFIC_STATUSES = {"畅通", "缓行", "拥堵", "严重拥堵", "未知"}


@dataclass
class TrafficSection:
    status: str
    meters: int


def traffic_sections(steps):
    sections = []
    for step in steps:
        for item in step.get("tmcs") or []:
            if not isinstance(item, dict):
                continue
            try:
                meters = int(item["tmc_distance"])
            except (KeyError, ValueError, TypeError, AttributeError):
                continue
            if meters >= 0:
                status = item.get("tmc_status")
                sections.append(TrafficSection(status if status in TRAFFIC_STATUSES else "未知",
                                               meters))
    return sections


def coordinate(value):
    lon, lat = map(float, value.split(","))
    if not (-180 <= lon <= 180 and -90 < lat < 90):
        raise ValueError("Invalid coordinates")
    return lon, lat


def parse_stops(text, *, minimum=2):
    stops = []
    for line in text.strip().splitlines():
        if not line.strip():
            continue
        name, location = line.rsplit("|", 1)
        lon, lat = coordinate(location)
        location = f"{lon:.6f},{lat:.6f}"
        if not name.strip() or (stops and location == stops[-1][1]):
            raise ValueError("Invalid stop")
        stops.append((name.strip(), location))
    if len(stops) < minimum:
        raise ValueError("At least two stops required")
    return stops


@dataclass
class Leg:
    origin: str
    destination: str
    seconds: int
    meters: int
    points: list
    traffic: list[TrafficSection]
    steps: list[dict]


@dataclass
class Plan:
    legs: list[Leg]
    seconds: int
    meters: int
    tolls: float | None
    number: int
    recommended: bool

    @property
    def roads(self):
        return list(dict.fromkeys(step["road"] for leg in self.legs for step in leg.steps
                                  if step["road"]))

    @cached_property
    def fingerprint(self):
        geometry = [leg.points for leg in self.legs]
        return sha256(repr(geometry).encode()).hexdigest()

    @cached_property
    def major_roads(self):
        # Keep the three longest named roads per leg, in travel order.
        result = []
        for leg in self.legs:
            lengths = {}
            for step in leg.steps:
                if road := step["road"]:
                    lengths[road] = lengths.get(road, 0) + step["meters"]
            longest = sorted(lengths, key=lengths.get, reverse=True)[:3]
            result.append([road for road in lengths if road in longest])
        return result



@dataclass
class Routes:
    plans: list[Plan]
    fetched_at: str
    chunked: bool


class AmapError(UpdateFailed):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Amap error {code}")


def parse_plan(path, stops, number):
    steps = path["steps"]
    ends = [i + 1 for i, step in enumerate(steps[:-1])
            if "到达途经" in ((step.get("navi") or {}).get("assistant_action") or "")
            or "到达途经" in step.get("instruction", "")]
    ends.append(len(steps))
    if len(ends) != len(stops) - 1:
        raise ValueError("Missing waypoint boundaries")

    legs = []
    start = 0
    for i, end in enumerate(ends):
        segment = steps[start:end]
        start = end
        points = [coordinate(p) for step in segment for p in step["polyline"].split(";") if p]
        if not points:
            raise ValueError("Missing route geometry")
        instructions = [
            {"text": step["instruction"], "road": step.get("road_name") or "",
             "meters": int(step["step_distance"])}
            for step in segment
        ]
        if any(not isinstance(item["text"], str) or not isinstance(item["road"], str)
               for item in instructions):
            raise ValueError("Invalid navigation step")
        legs.append(Leg(stops[i][0], stops[i + 1][0],
                        sum(int(step["cost"]["duration"]) for step in segment),
                        sum(item["meters"] for item in instructions), points,
                        traffic_sections(segment), instructions))
    cost = path["cost"]
    tolls = cost.get("tolls")
    return Plan(legs, int(cost["duration"]), int(path["distance"]),
                float(tolls) if tolls not in (None, "", []) else None,
                number=number, recommended=number == 1)


async def fetch_plans(session, key, stops):
    params = dict(key=key, origin=stops[0][1], destination=stops[-1][1], strategy=32,
                  show_fields="cost,polyline,tmcs,navi")
    if len(stops) > 2:
        params["waypoints"] = ";".join(location for _, location in stops[1:-1])
    try:
        for attempt in range(2):
            async with session.get("https://restapi.amap.com/v5/direction/driving",
                                   params=params, timeout=aiohttp.ClientTimeout(total=15),
                                   raise_for_status=True) as response:
                data = await response.json()
            if data.get("infocode") != "10021" or attempt:
                break
            await asyncio.sleep(1.1)
        if data["status"] != "1":
            raise AmapError(str(data.get("infocode", "unknown")))
        plans = []
        for number, path in enumerate(data["route"]["paths"], start=1):
            try:
                plans.append(parse_plan(path, stops, number))
            except (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError):
                continue
        if not plans:
            raise ValueError("No route")
        return plans
    except (aiohttp.ClientError, asyncio.TimeoutError):
        raise UpdateFailed("Amap request failed") from None
    except (KeyError, IndexError, TypeError, ValueError):
        raise UpdateFailed("Incomplete driving route from Amap") from None


async def fetch_route(session, key, stops):
    # The driving API accepts at most 16 intermediate waypoints per request.
    batches = []
    for start in range(0, len(stops) - 1, 17):
        batches.append(await fetch_plans(session, key, stops[start:start + 18]))
    plans = batches[0]
    if len(batches) > 1:
        plans = []
        for rank in range(max(map(len, batches))):
            parts = [batch[rank] if rank < len(batch) else batch[0] for batch in batches]
            tolls = [part.tolls for part in parts]
            plans.append(Plan([leg for part in parts for leg in part.legs],
                              sum(part.seconds for part in parts), sum(part.meters for part in parts),
                              sum(tolls) if None not in tolls else None,
                              number=rank + 1, recommended=all(part.recommended for part in parts)))
    return Routes(plans, datetime.now(timezone.utc).isoformat(), len(batches) > 1)
