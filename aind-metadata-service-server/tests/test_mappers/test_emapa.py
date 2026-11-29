"""Tests cached EMAPA lookups"""

import logging
from unittest.mock import MagicMock, patch

import pytest
from aind_data_schema_models.mouse_anatomy import InjectionTargets
from redis import Redis, RedisError

from aind_metadata_service_server.mappers import emapa
from aind_metadata_service_server.mappers.emapa import get_injection_target


@pytest.fixture(autouse=True)
def reset_emapa_cache():
    """Clear the in-process cache and Redis client between tests."""
    emapa._local_cache.clear()
    emapa._get_redis.cache_clear()
    yield
    emapa._local_cache.clear()
    emapa._get_redis.cache_clear()


@pytest.fixture()
def mock_redis():
    """Patch the Redis client used by the cache."""
    redis = MagicMock()
    with patch.object(emapa, "_get_redis", return_value=redis):
        yield redis


class TestEmapa:
    """Tests for get_injection_target."""

    def test_matches_injection_targets(self, mock_emapa_api):
        """Tests the result equals the library's InjectionTargets value."""
        assert (
            get_injection_target("RETRO_ORBITAL")
            == InjectionTargets.RETRO_ORBITAL
        )
        assert (
            get_injection_target("INTRAPERITONEAL")
            == InjectionTargets.INTRAPERITONEAL
        )

    def test_in_process_cache_without_redis(self, mock_emapa_api):
        """Tests repeated lookups only query EMAPA once without Redis."""
        get_injection_target("RETRO_ORBITAL")
        get_injection_target("RETRO_ORBITAL")
        mock_emapa_api.assert_called_once_with("venous sinus")

    def test_redis_hit_skips_lookup(self, mock_emapa_api, mock_redis):
        """Tests a cached Redis value is used without querying EMAPA."""
        mock_redis.get.return_value = b"17180"
        target = get_injection_target("RETRO_ORBITAL")
        assert target.registry_identifier == "17180"
        mock_redis.get.assert_called_once_with(
            "aind-metadata-service:emapa:venous sinus"
        )
        mock_emapa_api.assert_not_called()

    def test_redis_miss_stores_lookup(self, mock_emapa_api, mock_redis):
        """Tests a Redis miss queries EMAPA and stores the result."""
        mock_redis.get.return_value = None
        target = get_injection_target("INTRAPERITONEAL")
        assert target.registry_identifier == "16246"
        mock_redis.set.assert_called_once_with(
            "aind-metadata-service:emapa:peritoneal cavity", "16246"
        )

    def test_redis_errors_fall_back_to_lookup(
        self, mock_emapa_api, mock_redis, caplog
    ):
        """Tests Redis failures are logged and the lookup still succeeds."""
        mock_redis.get.side_effect = RedisError("connection refused")
        mock_redis.set.side_effect = RedisError("connection refused")
        with caplog.at_level(logging.WARNING):
            target = get_injection_target("RETRO_ORBITAL")
        assert target.registry_identifier == "17180"
        assert "EMAPA cache read failed" in caplog.text
        assert "EMAPA cache write failed" in caplog.text

    def test_not_found_raises_and_is_not_cached(self):
        """Tests a missing EMAPA id raises and is retried next time."""
        with patch(
            "aind_data_schema_models.mouse_anatomy.get_emapa_id",
            return_value=None,
        ) as mock_get_emapa_id:
            for _ in range(2):
                with pytest.raises(ValueError):
                    get_injection_target("RETRO_ORBITAL")
        assert mock_get_emapa_id.call_count == 2

    def test_get_redis_uses_settings(self):
        """Tests the Redis client is only created when a url is set."""
        with patch.object(emapa, "get_settings") as mock_settings:
            mock_settings.return_value.redis_url = None
            assert emapa._get_redis() is None
            emapa._get_redis.cache_clear()
            redis_url = MagicMock()
            redis_url.unicode_string.return_value = "redis://localhost:6379"
            mock_settings.return_value.redis_url = redis_url
            assert isinstance(emapa._get_redis(), Redis)
