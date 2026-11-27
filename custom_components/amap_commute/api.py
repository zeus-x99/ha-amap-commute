"""Requests shared by Amap driving directions and place search."""

import asyncio

import aiohttp

from homeassistant.helpers.update_coordinator import UpdateFailed


class AmapError(UpdateFailed):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Amap error {code}")


async def request_json(session, endpoint, params, *, timeout):
    url = f"https://restapi.amap.com/v5/{endpoint}"
    try:
        for attempt in range(2):
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=timeout),
                                   raise_for_status=True) as response:
                data = await response.json()
            if not isinstance(data, dict):
                raise ValueError("Invalid Amap response")
            if data.get("infocode") != "10021" or attempt:
                break
            await asyncio.sleep(1.1)
        if data["status"] != "1":
            raise AmapError(str(data.get("infocode", "unknown")))
        return data
    except (aiohttp.ClientError, TimeoutError, KeyError, ValueError):
        raise UpdateFailed("Amap request failed") from None
