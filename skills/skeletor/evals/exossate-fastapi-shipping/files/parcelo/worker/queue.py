import json
from functools import lru_cache

import redis

from parcelo.config import get_settings

QUEUE = "parcelo:jobs"


@lru_cache
def client() -> redis.Redis:
    return redis.Redis.from_url(get_settings().redis_url)


def enqueue(kind: str, data: dict) -> None:
    client().rpush(QUEUE, json.dumps({"kind": kind, "data": data}))


def take(timeout: int = 5) -> dict | None:
    item = client().blpop([QUEUE], timeout=timeout)
    return json.loads(item[1]) if item else None
