"""On-chain Bittensor Gamma & Runtime V498 service discovery utilities."""

from __future__ import annotations

import asyncio
import time
from typing import Any
import httpx

from config import TAOSTATS_BASE_URL


def fetch_gamma_services_via_taostats(
    taostats_api_key: str,
    *,
    timeout_seconds: float = 20.0,
) -> tuple[list[dict[str, Any]], str, float]:
    """Query Taostats Gamma service registry (/v1/gamma/services & /v1/gamma/subnets)."""
    if not taostats_api_key:
        return (
            [],
            "TAOSTATS_API_KEY is not set. Create a free API key at https://taostats.io/pro/ to query live Gamma services.",
            0.0,
        )

    headers = {"Authorization": taostats_api_key.strip()}
    started = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            svc_resp = client.get(f"{TAOSTATS_BASE_URL}/gamma/services", headers=headers)
            sub_resp = client.get(f"{TAOSTATS_BASE_URL}/gamma/subnets", headers=headers)
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)

        if svc_resp.status_code >= 400:
            return [], f"Taostats HTTP {svc_resp.status_code}: {svc_resp.text[:220]}", elapsed_ms

        svc_json = svc_resp.json()
        rows = svc_json.get("data", svc_json) if isinstance(svc_json, dict) else svc_json
        if not isinstance(rows, list):
            rows = []

        # Enrich with subnet Gamma status if available
        if sub_resp.status_code < 400 and not rows:
            sub_json = sub_resp.json()
            sub_rows = sub_json.get("data", sub_json) if isinstance(sub_json, dict) else sub_json
            if isinstance(sub_rows, list):
                rows = sub_rows

        return rows, f"Fetched {len(rows)} Gamma records from Taostats.", elapsed_ms
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        return [], f"Taostats request failed: {exc}", elapsed_ms


def discover_via_bittensor_sdk(network: str = "finney") -> tuple[list[dict[str, Any]], str]:
    """Run native `bt.services.discover()` when Bittensor SDK (>=11.3.8) is installed."""
    try:
        import bittensor as bt
    except ImportError:
        return (
            [],
            "Native `bittensor` SDK is not installed in this Windows environment (prebuilt wheels target Linux/macOS/WSL2). Use Taostats Gamma Explorer above or deploy on Linux.",
        )

    if not hasattr(bt, "services") or not hasattr(bt.services, "discover"):
        return [], "Installed `bittensor` package does not expose Runtime V498 `bt.services.discover()`."

    async def _discover() -> Any:
        async with bt.Subtensor(network=network) as client:
            return await bt.services.discover(client)

    try:
        published = asyncio.run(_discover())
        items = published if isinstance(published, list) else list(published or [])
        normalized = [item if isinstance(item, dict) else {"service": str(item)} for item in items]
        return normalized, f"Discovered {len(normalized)} services directly via bt.services.discover()."
    except Exception as exc:
        return [], f"bt.services.discover() failed: {exc}"
