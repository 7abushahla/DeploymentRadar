import httpx
import pytest

from pipeline import http


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    delays = []
    monkeypatch.setattr(http.time, "sleep", lambda s: delays.append(s))
    http._last_call.clear()
    return delays


def _client(handler):
    return http.make_client(transport=httpx.MockTransport(handler))


def test_user_agent_without_email(monkeypatch):
    monkeypatch.delenv("RADAR_CONTACT_EMAIL", raising=False)
    assert _client(lambda r: httpx.Response(200)).headers["User-Agent"] == "DeploymentRadar/0.1"


def test_user_agent_with_email(monkeypatch):
    monkeypatch.setenv("RADAR_CONTACT_EMAIL", "test@example.org")
    ua = _client(lambda r: httpx.Response(200)).headers["User-Agent"]
    assert "mailto:test@example.org" in ua


def test_retries_on_429_then_succeeds(no_sleep):
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(429, headers={"Retry-After": "7"})
        return httpx.Response(200, json={"ok": True})

    assert http.get_json(_client(handler), "https://api.example.org/x", min_interval=0) == {"ok": True}
    assert len(calls) == 2
    assert 7.0 in no_sleep


def test_backoff_doubles_on_5xx(no_sleep):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(503) if len(calls) < 3 else httpx.Response(200, text="fine")

    assert http.get_text(_client(handler), "https://api.example.org/y", min_interval=0) == "fine"
    assert no_sleep[:2] == [1.0, 2.0]


def test_raises_after_retries():
    with pytest.raises(http.FetchError) as info:
        http.get_json(_client(lambda r: httpx.Response(500)), "https://api.example.org/z", min_interval=0, retries=2)
    assert info.value.status == 500


def test_404_raises_without_retry():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(404)

    with pytest.raises(http.FetchError) as info:
        http.get_text(_client(handler), "https://api.example.org/missing", min_interval=0)
    assert info.value.status == 404 and len(calls) == 1


def test_min_interval_spaces_calls_to_same_host(monkeypatch, no_sleep):
    clock = iter([100.0, 100.0, 100.2, 100.2])
    monkeypatch.setattr(http.time, "monotonic", lambda: next(clock))
    c = _client(lambda r: httpx.Response(200, text="a"))
    http.get_text(c, "https://h.example.org/1", min_interval=1.0)
    http.get_text(c, "https://h.example.org/2", min_interval=1.0)
    assert no_sleep and abs(no_sleep[-1] - 0.8) < 1e-9
