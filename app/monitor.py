from __future__ import annotations

import time
from collections import deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Optional, Tuple

import httpx
from pydantic import BaseModel

from .config import MonitorConfig


class MonitorResult(BaseModel):
    name: str
    url: str
    method: str
    expected_status: int
    status_code: Optional[int]
    ok: bool
    state: str
    latency_ms: Optional[float]
    checked_at: str
    error: Optional[str] = None


class StatusSnapshot(BaseModel):
    ok: bool
    checked_at: str
    monitors: List[MonitorResult]
    history: Dict[str, List[MonitorResult]]


class MonitorHistory:
    def __init__(self, max_entries: int = 20) -> None:
        self.max_entries = max_entries
        self._items: Dict[str, Deque[MonitorResult]] = {}

    def add(self, result: MonitorResult) -> None:
        bucket = self._items.setdefault(result.name, deque(maxlen=self.max_entries))
        bucket.appendleft(result)

    def as_dict(self) -> Dict[str, List[MonitorResult]]:
        return {name: list(results) for name, results in self._items.items()}


def evaluate_status(status_code: Optional[int], expected_status: int, error: Optional[str] = None) -> Tuple[bool, str]:
    if error:
        return False, "down"
    if status_code == expected_status:
        return True, "up"
    return False, "degraded"


async def check_monitor(monitor: MonitorConfig, client: Optional[httpx.AsyncClient] = None) -> MonitorResult:
    checked_at = datetime.now(timezone.utc).isoformat()
    start = time.perf_counter()
    owns_client = client is None
    active_client = client or httpx.AsyncClient(follow_redirects=True)

    try:
        response = await active_client.request(
            monitor.method,
            str(monitor.url),
            timeout=monitor.timeout,
        )
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        ok, state = evaluate_status(response.status_code, monitor.expected_status)
        return MonitorResult(
            name=monitor.name,
            url=str(monitor.url),
            method=monitor.method,
            expected_status=monitor.expected_status,
            status_code=response.status_code,
            ok=ok,
            state=state,
            latency_ms=latency_ms,
            checked_at=checked_at,
        )
    except httpx.TimeoutException as exc:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        ok, state = evaluate_status(None, monitor.expected_status, "timeout")
        return _error_result(monitor, checked_at, latency_ms, state, "timeout", exc)
    except httpx.HTTPError as exc:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        ok, state = evaluate_status(None, monitor.expected_status, str(exc))
        return _error_result(monitor, checked_at, latency_ms, state, str(exc), exc)
    finally:
        if owns_client:
            await active_client.aclose()


def _error_result(
    monitor: MonitorConfig,
    checked_at: str,
    latency_ms: float,
    state: str,
    message: str,
    exc: Exception,
) -> MonitorResult:
    return MonitorResult(
        name=monitor.name,
        url=str(monitor.url),
        method=monitor.method,
        expected_status=monitor.expected_status,
        status_code=None,
        ok=False,
        state=state,
        latency_ms=latency_ms,
        checked_at=checked_at,
        error=message or exc.__class__.__name__,
    )


def snapshot_to_plain(snapshot: StatusSnapshot) -> dict[str, Any]:
    return snapshot.model_dump(mode="json")
