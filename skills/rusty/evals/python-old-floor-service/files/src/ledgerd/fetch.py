"""Fetch supplier feeds concurrently."""

import asyncio
from typing import List

import aiohttp
from async_timeout import timeout


async def fetch_one(session: aiohttp.ClientSession, url: str) -> bytes:
    async with timeout(10):
        async with session.get(url) as reply:
            return await reply.read()


async def fetch_all(urls: List[str]) -> List[bytes]:
    async with aiohttp.ClientSession() as session:
        # If one feed fails we want the others cancelled, but today they keep running.
        return await asyncio.gather(*(fetch_one(session, url) for url in urls))


def fetch_blocking(urls: List[str]) -> List[bytes]:
    loop = asyncio.get_event_loop()
    return loop.run_until_complete(asyncio.wait_for(fetch_all(urls), 60))
