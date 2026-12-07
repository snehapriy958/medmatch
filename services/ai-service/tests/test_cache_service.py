from unittest.mock import MagicMock, patch

from redis.exceptions import RedisError

from app.cache.cache_service import CacheService


def _make_service():
    client = MagicMock()
    with patch("app.cache.cache_service.RedisClient.get_client", return_value=client):
        service = CacheService()
    return service, client


def test_cache_get_handles_miss_string_bytes_and_errors():
    service, client = _make_service()

    client.get.return_value = None
    assert service.get("missing") is None

    client.get.return_value = '{"ok": true}'
    assert service.get("str-key") == {"ok": True}

    client.get.return_value = b'{"count": 2}'
    assert service.get("bytes-key") == {"count": 2}

    client.get.return_value = "{not-json"
    assert service.get("bad-json") is None

    client.get.side_effect = RedisError("redis down")
    assert service.get("redis-err") is None

    client.get.side_effect = RuntimeError("unexpected")
    assert service.get("runtime-err") is None


def test_cache_set_validates_ttl_and_handles_errors():
    service, client = _make_service()

    assert service.set("k", {"a": 1}, ttl=0) is False
    client.set.assert_not_called()

    client.set.return_value = True
    assert service.set("k", {"a": 1}, ttl=60) is True
    client.set.assert_called_once()

    with patch("app.cache.cache_service.json.dumps", side_effect=TypeError("bad")):
        assert service.set("k", object(), ttl=60) is False

    client.set.side_effect = RedisError("redis down")
    assert service.set("k", {"a": 1}, ttl=60) is False

    client.set.side_effect = RuntimeError("unexpected")
    assert service.set("k", {"a": 1}, ttl=60) is False


def test_cache_delete_and_exists_handle_success_and_errors():
    service, client = _make_service()

    client.delete.return_value = 1
    assert service.delete("k") is True
    client.delete.side_effect = RedisError("down")
    assert service.delete("k") is False
    client.delete.side_effect = RuntimeError("err")
    assert service.delete("k") is False

    client.exists.return_value = 1
    assert service.exists("k") is True
    client.exists.side_effect = RedisError("down")
    assert service.exists("k") is False
    client.exists.side_effect = RuntimeError("err")
    assert service.exists("k") is False
