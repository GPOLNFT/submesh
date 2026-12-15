"""Real live connectivity health checks for SubMesh Bittensor subnets."""

from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import Literal
from pydantic import BaseModel
import httpx

from config import SUBNET_REGISTRY, TAOSTATS_BASE_URL, get_api_key


class SubnetHealthStatus(BaseModel):
    """Lightweight reachability & auth ping result (separate from full task execution)."""

    key: str
    name: str
    netuid: int | None
    status: Literal["verified_live", "auth_error", "offline", "no_key"]
    check_type: Literal["reachability_ping", "no_key"] = "reachability_ping"
    latency_ms: float = 0.0
    http_status: int | None = None
    detail: str = ""
    checked_at: str


def _ping_endpoint(
    url: str,
    headers: dict[str, str],
    *,
    method: str = "GET",
    json_body: dict | None = None,
    timeout_seconds: float = 8.0,
    transport: httpx.BaseTransport | None = None,
) -> tuple[str, float, int | None, str]:
    started = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_seconds, transport=transport) as client:
            resp = (
                client.post(url, headers=headers, json=json_body)
                if method == "POST"
                else client.get(url, headers=headers)
            )
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        if resp.status_code in {401, 403}:
            return "auth_error", elapsed_ms, resp.status_code, f"Authentication rejected (HTTP {resp.status_code})."
        if resp.status_code < 400:
            return "verified_live", elapsed_ms, resp.status_code, f"HTTP {resp.status_code} OK"
        return "offline", elapsed_ms, resp.status_code, f"HTTP {resp.status_code}: {resp.text[:120]}"
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        return "offline", elapsed_ms, None, str(exc)[:140]


def check_subnet_health(
    key: str,
    runtime_keys: dict[str, str] | None = None,
    *,
    transport: httpx.BaseTransport | None = None,
) -> SubnetHealthStatus:
    """Perform a lightweight real HTTP check instead of assuming a key means healthy."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    if key == "taostats":
        api_key = get_api_key("TAOSTATS_API_KEY", runtime_keys)
        if not api_key:
            return SubnetHealthStatus(
                key="taostats",
                name="Taostats Gamma API",
                netuid=None,
                status="no_key",
                detail="TAOSTATS_API_KEY not configured.",
                checked_at=now_str,
            )
        status, lat, code, detail = _ping_endpoint(
            f"{TAOSTATS_BASE_URL}/gamma/subnets",
            {"Authorization": api_key},
            transport=transport,
        )
        return SubnetHealthStatus(
            key="taostats",
            name="Taostats Gamma API",
            netuid=None,
            status=status,  # type: ignore[arg-type]
            latency_ms=lat,
            http_status=code,
            detail=detail,
            checked_at=now_str,
        )

    spec = SUBNET_REGISTRY[key]
    api_key = get_api_key(spec.env_key, runtime_keys)
    if not api_key:
        return SubnetHealthStatus(
            key=spec.key,
            name=spec.name,
            netuid=spec.netuid,
            status="no_key",
            detail=f"{spec.env_key} not configured.",
            checked_at=now_str,
        )

    if spec.key in {"sybil", "chutes", "heyditto", "nineteen", "corcel"}:
        url = f"{spec.base_url.rstrip('/')}/models"
        headers = {"Authorization": f"Bearer {api_key}"}
        status, lat, code, detail = _ping_endpoint(url, headers, transport=transport)
    else:
        # DeSearch SN22 lightweight query check
        url = f"{spec.base_url.rstrip('/')}/search"
        headers = {"Authorization": api_key, "Content-Type": "application/json"}
        status, lat, code, detail = _ping_endpoint(
            url,
            headers,
            method="POST",
            json_body={"query": "bittensor", "num": 1},
            transport=transport,
        )

    return SubnetHealthStatus(
        key=spec.key,
        name=spec.name,
        netuid=spec.netuid,
        status=status,  # type: ignore[arg-type]
        latency_ms=lat,
        http_status=code,
        detail=detail,
        checked_at=now_str,
    )


def check_all_subnets_health(
    runtime_keys: dict[str, str] | None = None,
) -> list[SubnetHealthStatus]:
    """Run health checks across all 4 configured subnets + Taostats Gamma API."""
    keys = [*SUBNET_REGISTRY.keys(), "taostats"]
    return [check_subnet_health(k, runtime_keys) for k in keys]
