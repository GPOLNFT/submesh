"""Zero-cost reachability, balance, and auth health checks for SubMesh subnets."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import time
from typing import Callable, Literal
from pydantic import BaseModel
import httpx

from config import SUBNET_REGISTRY, TAOSTATS_BASE_URL, get_api_key


class SubnetHealthStatus(BaseModel):
    """Lightweight reachability/balance ping result (separate from task execution)."""

    key: str
    name: str
    netuid: int | None
    status: Literal["verified_live", "no_balance", "auth_error", "offline", "no_key"]
    check_type: Literal["reachability_ping", "balance_check", "no_key"] = "reachability_ping"
    latency_ms: float = 0.0
    http_status: int | None = None
    balance_usd: float | None = None
    detail: str = ""
    checked_at: str


def _ping_endpoint(
    url: str,
    headers: dict[str, str],
    *,
    timeout_seconds: float = 8.0,
    transport: httpx.BaseTransport | None = None,
) -> tuple[str, float, int | None, str]:
    started = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_seconds, transport=transport) as client:
            resp = client.get(url, headers=headers)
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
    """Perform a non-billable HTTP reachability or balance check."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    if key == "taostats":
        api_key = get_api_key("TAOSTATS_API_KEY", runtime_keys)
        if not api_key:
            return SubnetHealthStatus(
                key="taostats",
                name="Taostats Gamma API",
                netuid=None,
                status="no_key",
                check_type="no_key",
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
            check_type="reachability_ping",
            latency_ms=lat,
            http_status=code,
            detail=detail,
            checked_at=now_str,
        )

    spec = SUBNET_REGISTRY[key]
    api_key = get_api_key(spec.env_key, runtime_keys)
    if not api_key:
        if spec.key == "nineteen":
            started = time.perf_counter()
            try:
                with httpx.Client(timeout=5.0, transport=transport) as client:
                    resp = client.post(
                        "https://rpc.blockmachine.io/",
                        json={"jsonrpc": "2.0", "id": 1, "method": "system_chain", "params": []},
                    )
                lat = round((time.perf_counter() - started) * 1000.0, 1)
                if resp.status_code < 400:
                    return SubnetHealthStatus(
                        key=spec.key,
                        name=spec.name,
                        netuid=spec.netuid,
                        status="verified_live",
                        check_type="reachability_ping",
                        latency_ms=lat,
                        http_status=resp.status_code,
                        detail="HTTP 200 OK (SN19 Blockmachine free JSON-RPC tier)",
                        checked_at=now_str,
                    )
            except Exception:
                pass
        return SubnetHealthStatus(
            key=spec.key,
            name=spec.name,
            netuid=spec.netuid,
            status="no_key",
            check_type="no_key",
            detail=f"{spec.env_key} not configured.",
            checked_at=now_str,
        )

    if spec.key == "desearch":
        # Zero-cost balance check (never triggers a billable POST /search)
        url = f"{spec.base_url.rstrip('/')}/desearch/balance"
        headers = {"Authorization": api_key}
        started = time.perf_counter()
        try:
            with httpx.Client(timeout=8.0, transport=transport) as client:
                resp = client.get(url, headers=headers)
            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
            if resp.status_code in {401, 403}:
                return SubnetHealthStatus(
                    key=spec.key,
                    name=spec.name,
                    netuid=spec.netuid,
                    status="auth_error",
                    check_type="balance_check",
                    latency_ms=elapsed_ms,
                    http_status=resp.status_code,
                    detail=f"Authentication rejected (HTTP {resp.status_code}).",
                    checked_at=now_str,
                )
            if resp.status_code < 400:
                data = resp.json()
                bal = float(data.get("balance_usd", 0.0))
                status = "verified_live" if bal > 0 else "no_balance"
                detail = f"Balance: ${bal:.2f} USD" if bal > 0 else "Balance $0.00 (add credit to enable search)"
                return SubnetHealthStatus(
                    key=spec.key,
                    name=spec.name,
                    netuid=spec.netuid,
                    status=status,
                    check_type="balance_check",
                    latency_ms=elapsed_ms,
                    http_status=resp.status_code,
                    balance_usd=bal,
                    detail=detail,
                    checked_at=now_str,
                )
            return SubnetHealthStatus(
                key=spec.key,
                name=spec.name,
                netuid=spec.netuid,
                status="offline",
                check_type="balance_check",
                latency_ms=elapsed_ms,
                http_status=resp.status_code,
                detail=f"HTTP {resp.status_code}: {resp.text[:120]}",
                checked_at=now_str,
            )
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
            return SubnetHealthStatus(
                key=spec.key,
                name=spec.name,
                netuid=spec.netuid,
                status="offline",
                check_type="balance_check",
                latency_ms=elapsed_ms,
                detail=str(exc)[:140],
                checked_at=now_str,
            )

    url = f"{spec.base_url.rstrip('/')}/models"
    headers = {"Authorization": f"Bearer {api_key}"}
    status, lat, code, detail = _ping_endpoint(url, headers, transport=transport)
    return SubnetHealthStatus(
        key=spec.key,
        name=spec.name,
        netuid=spec.netuid,
        status=status,  # type: ignore[arg-type]
        check_type="reachability_ping",
        latency_ms=lat,
        http_status=code,
        detail=detail,
        checked_at=now_str,
    )


def check_all_subnets_health(
    runtime_keys: dict[str, str] | None = None,
) -> list[SubnetHealthStatus]:
    """Run health/balance checks in parallel across all active subnets + Taostats."""
    keys = [*SUBNET_REGISTRY.keys(), "taostats"]
    with ThreadPoolExecutor(max_workers=len(keys)) as pool:
        return list(pool.map(lambda k: check_subnet_health(k, runtime_keys), keys))


def is_sn22_search_ready(
    health_map: dict[str, SubnetHealthStatus] | None,
    runtime_keys: dict[str, str] | None = None,
    *,
    probe_fn: Callable[[dict[str, str] | None], SubnetHealthStatus] | None = None,
) -> tuple[bool, SubnetHealthStatus | None]:
    """Return True only when SN22 has a key AND balance check confirms verified_live."""
    if not get_api_key("DESEARCH_API_KEY", runtime_keys):
        return False, None
    existing = (health_map or {}).get("desearch")
    if existing is None:
        existing = probe_fn(runtime_keys) if probe_fn else check_subnet_health("desearch", runtime_keys)
    return existing.status == "verified_live", existing
