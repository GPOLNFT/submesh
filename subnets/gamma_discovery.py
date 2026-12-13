"""On-chain Bittensor Finney RPC, public SN64 catalog, and Gamma/V498 service discovery."""

from __future__ import annotations

import asyncio
import time
from typing import Any
import httpx

from config import TAOSTATS_BASE_URL

FINNEY_PUBLIC_RPC = "https://bittensor-finney.api.onfinality.io/public"
CHUTES_MODELS_URL = "https://llm.chutes.ai/v1/models"


def fetch_finney_chain_status(
    *,
    timeout_seconds: float = 10.0,
    transport: httpx.BaseTransport | None = None,
) -> tuple[dict[str, Any], str, float]:
    """Query free, keyless Bittensor Finney mainnet JSON-RPC for live chain/block telemetry."""
    started = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_seconds, transport=transport) as client:
            chain_resp = client.post(
                FINNEY_PUBLIC_RPC,
                json={"jsonrpc": "2.0", "id": 1, "method": "system_chain", "params": []},
            )
            hdr_resp = client.post(
                FINNEY_PUBLIC_RPC,
                json={"jsonrpc": "2.0", "id": 2, "method": "chain_getHeader", "params": []},
            )
            health_resp = client.post(
                FINNEY_PUBLIC_RPC,
                json={"jsonrpc": "2.0", "id": 3, "method": "system_health", "params": []},
            )
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)

        if chain_resp.status_code >= 400 or hdr_resp.status_code >= 400:
            return {}, f"Finney RPC HTTP {chain_resp.status_code}/{hdr_resp.status_code}", elapsed_ms

        chain_name = str(chain_resp.json().get("result", "Bittensor"))
        block_hex = str(hdr_resp.json().get("result", {}).get("number", "0x0"))
        block_number = int(block_hex, 16)
        health = health_resp.json().get("result", {}) if health_resp.status_code < 400 else {}

        info = {
            "chain": chain_name,
            "block_number": block_number,
            "peers": health.get("peers", "n/a"),
            "is_syncing": health.get("isSyncing", False),
            "rpc_endpoint": FINNEY_PUBLIC_RPC,
        }
        return info, f"Connected live to {chain_name} Finney block #{block_number:,}.", elapsed_ms
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        return {}, f"Finney RPC query failed: {exc}", elapsed_ms


def fetch_chutes_live_models(
    *,
    timeout_seconds: float = 10.0,
    transport: httpx.BaseTransport | None = None,
) -> tuple[list[dict[str, Any]], str, float]:
    """Fetch public live open-weight models currently hosted on Subnet 64 (Chutes)."""
    started = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_seconds, transport=transport) as client:
            resp = client.get(CHUTES_MODELS_URL)
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)

        if resp.status_code >= 400:
            return [], f"Chutes catalog HTTP {resp.status_code}", elapsed_ms

        raw_models = resp.json().get("data", [])
        rows = [
            {
                "Model ID": m.get("id", ""),
                "Owner": m.get("owned_by", "chutes"),
                "Max Context": m.get("context_length") or m.get("max_model_len") or "—",
            }
            for m in raw_models
            if isinstance(m, dict) and m.get("id")
        ]
        return rows, f"Fetched {len(rows)} live Subnet 64 models (no API key required).", elapsed_ms
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        return [], f"Chutes model catalog failed: {exc}", elapsed_ms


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
            "Native `bittensor` SDK is not installed in this Windows environment (prebuilt wheels target Linux/macOS/WSL2). Use Finney Public RPC or Taostats Gamma Explorer above.",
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
