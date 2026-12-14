from mordecai.provider_pool import ProviderKeyPool


def test_key_pool_rotates_without_exposing_secrets() -> None:
    pool = ProviderKeyPool({"openai-compatible": ["key-a", "key-b", "key-c"]})
    assert pool.next_key("openai-compatible") == "key-a"
    assert pool.next_key("openai-compatible") == "key-b"
    assert pool.next_key("openai-compatible") == "key-c"
    assert pool.next_key("openai-compatible") == "key-a"
    snapshot = pool.snapshot()
    assert snapshot["openai-compatible"]["key_count"] == 3
    assert "key-a" not in repr(snapshot)


def test_key_pool_marks_failed_keys_and_skips_them() -> None:
    pool = ProviderKeyPool({"provider": ["one", "two"]})
    pool.mark_failed("provider", "one")
    assert pool.next_key("provider") == "two"
    assert pool.next_key("provider") == "two"


def test_empty_or_unknown_provider_returns_none() -> None:
    pool = ProviderKeyPool({})
    assert pool.next_key("missing") is None
