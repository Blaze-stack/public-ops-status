import httpx
import respx

from app.config import MonitorConfig
from app.monitor import MonitorHistory, check_monitor, evaluate_status


def test_evaluate_status():
    assert evaluate_status(200, 200) == (True, "up")
    assert evaluate_status(503, 200) == (False, "degraded")
    assert evaluate_status(None, 200, "timeout") == (False, "down")


@respx.mock
async def test_check_monitor_success():
    route = respx.get("https://status.example.com/health").mock(return_value=httpx.Response(200))
    monitor = MonitorConfig(
        name="Status",
        url="https://status.example.com/health",
        expected_status=200,
        timeout=1,
    )

    result = await check_monitor(monitor)

    assert route.called
    assert result.ok is True
    assert result.state == "up"
    assert result.status_code == 200
    assert result.latency_ms is not None


@respx.mock
async def test_check_monitor_degraded_status():
    respx.head("https://edge.example.com/health").mock(return_value=httpx.Response(500))
    monitor = MonitorConfig(
        name="EdgePower",
        url="https://edge.example.com/health",
        expected_status=200,
        timeout=1,
        method="HEAD",
    )

    result = await check_monitor(monitor)

    assert result.ok is False
    assert result.state == "degraded"
    assert result.status_code == 500


def test_history_keeps_recent_entries():
    history = MonitorHistory(max_entries=2)
    base = MonitorConfig(name="One", url="https://one.example.com", expected_status=200)

    first = base.model_dump()
    second = base.model_dump()
    third = base.model_dump()
    first["name"] = second["name"] = third["name"] = "One"

    import app.monitor as monitor_module

    history.add(
        monitor_module.MonitorResult(
            name="One",
            url="https://one.example.com/",
            method="GET",
            expected_status=200,
            status_code=200,
            ok=True,
            state="up",
            latency_ms=1,
            checked_at="2026-01-01T00:00:00+00:00",
        )
    )
    history.add(
        monitor_module.MonitorResult(
            name="One",
            url="https://one.example.com/",
            method="GET",
            expected_status=200,
            status_code=500,
            ok=False,
            state="degraded",
            latency_ms=2,
            checked_at="2026-01-01T00:01:00+00:00",
        )
    )
    history.add(
        monitor_module.MonitorResult(
            name="One",
            url="https://one.example.com/",
            method="GET",
            expected_status=200,
            status_code=200,
            ok=True,
            state="up",
            latency_ms=3,
            checked_at="2026-01-01T00:02:00+00:00",
        )
    )

    assert len(history.as_dict()["One"]) == 2
    assert history.as_dict()["One"][0].latency_ms == 3
