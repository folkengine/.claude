"""Configuration loading."""

from types import MappingProxyType
from typing import Any, Dict, Mapping

import tomli

_MISSING = object()

DEFAULTS: Mapping[str, Any] = MappingProxyType({"port": 8080, "workers": 4, "timezone": "Europe/Vienna"})


def load(path: str) -> Dict[str, Any]:
    with open(path, "rb") as handle:
        loaded = tomli.load(handle)
    return {**DEFAULTS, **loaded}


def read_notes(path: str) -> str:
    with open(path) as handle:
        return handle.read()


def lookup(config: Mapping[str, Any], key: str, default: Any = _MISSING) -> Any:
    value = config.get(key, _MISSING)
    if value is _MISSING:
        if default is _MISSING:
            raise KeyError(key)
        return default
    return value
