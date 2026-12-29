from shopapi.app import health


def test_health() -> None:
    assert health() == {"status": "ok"}
