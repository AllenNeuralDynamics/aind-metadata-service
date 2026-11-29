"""Cached EMAPA lookups for mouse anatomy injection targets.

Accessing an attribute on aind_data_schema_models' InjectionTargets makes a
blocking HTTP request to the EBI OLS API every time. This module resolves
the EMAPA id once and caches it in Redis (or in-process when no Redis url
is configured).
"""

import logging
from functools import lru_cache
from typing import Optional

from aind_data_schema_models import mouse_anatomy
from aind_data_schema_models.mouse_anatomy import (
    InjectionTargets,
    MouseAnatomyModel,
)
from aind_data_schema_models.registries import Registry
from redis import Redis, RedisError

from aind_metadata_service_server.configs import get_settings

KEY_PREFIX = "aind-metadata-service:emapa:"
_local_cache: dict = {}


@lru_cache(maxsize=1)
def _get_redis() -> Optional[Redis]:
    """Redis client, or None when no Redis url is configured."""
    redis_url = get_settings().redis_url
    if redis_url is None:
        return None
    return Redis.from_url(redis_url.unicode_string(), socket_timeout=2)


def _lookup_emapa_id(name: str) -> str:
    """Query the EMAPA ontology, raising like InjectionTargets does."""
    emapa_id = mouse_anatomy.get_emapa_id(name)
    if not emapa_id:
        raise ValueError(f"Could not find EMAPA ID for {name}")
    return emapa_id


def _get_emapa_id(name: str) -> str:
    """EMAPA id for an anatomy name, from the cache when possible."""
    redis = _get_redis()
    if redis is None:
        if name not in _local_cache:
            _local_cache[name] = _lookup_emapa_id(name)
        return _local_cache[name]

    key = KEY_PREFIX + name
    try:
        cached = redis.get(key)
        if cached is not None:
            return cached.decode()
    except RedisError as e:
        logging.warning(f"EMAPA cache read failed for {name}: {e}")
    emapa_id = _lookup_emapa_id(name)
    try:
        redis.set(key, emapa_id)
    except RedisError as e:
        logging.warning(f"EMAPA cache write failed for {name}: {e}")
    return emapa_id


def get_injection_target(attribute: str) -> MouseAnatomyModel:
    """
    Cached equivalent of getattr(InjectionTargets, attribute).

    Parameters
    ----------
    attribute : str
      An InjectionTargets attribute, e.g. "RETRO_ORBITAL"

    Returns
    -------
    MouseAnatomyModel

    """
    # Reading __dict__ bypasses the metaclass lookup and gives the raw name
    name = InjectionTargets.__dict__[attribute]
    return MouseAnatomyModel(
        name=name,
        registry=Registry.EMAPA,
        registry_identifier=_get_emapa_id(name),
    )
