"""On-chain Bittensor Finney RPC, public SN64 catalog, and Taostats Gamma analytics/URLs."""

from __future__ import annotations

import asyncio
import time
from typing import Any
import httpx

from config import TAOSTATS_BASE_URL

FINNEY_PUBLIC_RPC = "https://bittensor-finney.api.onfinality.io/public"
SN19_BLOCKMACHINE_RPC = "https://rpc.blockmachine.io/"
CHUTES_MODELS_URL = "https://llm.chutes.ai/v1/models"
_CHUTES_CACHE_TTL = 600.0
_CHUTES_CATALOG_CACHE: tuple[float, list[dict[str, Any]], str] | None = None


def clear_chutes_catalog_cache() -> None:
    """Reset the in-memory SN64 model catalog cache."""
    global _CHUTES_CATALOG_CACHE
    _CHUTES_CATALOG_CACHE = None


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


def fetch_sn19_blockmachine_status(
    *,
    timeout_seconds: float = 8.0,
    transport: httpx.BaseTransport | None = None,
) -> tuple[dict[str, Any], str, float]:
    """Query Bittensor Subnet 19 (Blockmachine) free-tier JSON-RPC without an API key."""
    started = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_seconds, transport=transport) as client:
            chain_resp = client.post(
                SN19_BLOCKMACHINE_RPC,
                json={"jsonrpc": "2.0", "id": 1, "method": "system_chain", "params": []},
            )
            hdr_resp = client.post(
                SN19_BLOCKMACHINE_RPC,
                json={"jsonrpc": "2.0", "id": 2, "method": "chain_getHeader", "params": []},
            )
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        if chain_resp.status_code >= 400 or hdr_resp.status_code >= 400:
            return {}, f"SN19 Blockmachine RPC HTTP {chain_resp.status_code}/{hdr_resp.status_code}", elapsed_ms

        chain_name = str(chain_resp.json().get("result", "Bittensor"))
        block_hex = str(hdr_resp.json().get("result", {}).get("number", "0x0"))
        block_number = int(block_hex, 16)
        info = {"chain": chain_name, "block_number": block_number, "rpc_endpoint": SN19_BLOCKMACHINE_RPC}
        return info, f"Verified {chain_name} block #{block_number:,} via SN19 Blockmachine free RPC.", elapsed_ms
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        return {}, f"SN19 Blockmachine RPC failed: {exc}", elapsed_ms


def fetch_chutes_live_models(
    *,
    timeout_seconds: float = 10.0,
    use_cache: bool = True,
    transport: httpx.BaseTransport | None = None,
) -> tuple[list[dict[str, Any]], str, float]:
    """Fetch public live open-weight models and pricing currently hosted on Subnet 64 (Chutes)."""
    global _CHUTES_CATALOG_CACHE
    if use_cache and transport is None and _CHUTES_CATALOG_CACHE is not None:
        ts, cached_rows, cached_msg = _CHUTES_CATALOG_CACHE
        if (time.monotonic() - ts) <= _CHUTES_CACHE_TTL and cached_rows:
            return list(cached_rows), cached_msg, 0.2

    started = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_seconds, transport=transport) as client:
            resp = client.get(CHUTES_MODELS_URL)
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)

        if resp.status_code >= 400:
            return [], f"Chutes catalog HTTP {resp.status_code}", elapsed_ms

        raw_models = resp.json().get("data", [])
        rows = []
        for m in raw_models:
            if not isinstance(m, dict) or not m.get("id"):
                continue
            pricing = m.get("pricing") if isinstance(m.get("pricing"), dict) else {}
            in_p = pricing.get("prompt")
            out_p = pricing.get("completion")
            price_str = f"${in_p}/{out_p} per 1M" if (in_p is not None and out_p is not None) else "—"
            rows.append(
                {
                    "Model ID": m.get("id", ""),
                    "Owner": m.get("owned_by", "chutes"),
                    "Max Context": m.get("context_length") or m.get("max_model_len") or "—",
                    "Pricing (USD)": price_str,
                }
            )
        msg = f"Fetched {len(rows)} live Subnet 64 models (no API key required)."
        if use_cache and transport is None and rows:
            _CHUTES_CATALOG_CACHE = (time.monotonic(), list(rows), msg)
        return rows, msg, elapsed_ms
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        return [], f"Chutes model catalog failed: {exc}", elapsed_ms


def fetch_gamma_services_via_taostats(
    taostats_api_key: str,
    *,
    timeout_seconds: float = 20.0,
    transport: httpx.BaseTransport | None = None,
) -> tuple[list[dict[str, Any]], str, float]:
    """Query Taostats Gamma spend analytics (/v1/gamma/services) & published URLs (/v1/gamma/service-urls)."""
    if not taostats_api_key:
        return (
            [],
            "TAOSTATS_API_KEY is not set. Create a free API key at https://taostats.io/pro/ to query live Gamma data.",
            0.0,
        )

    headers = {"Authorization": taostats_api_key.strip()}
    started = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_seconds, transport=transport) as client:
            svc_resp = client.get(f"{TAOSTATS_BASE_URL}/gamma/services", headers=headers)
            urls_resp = client.get(f"{TAOSTATS_BASE_URL}/gamma/service-urls", headers=headers)
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)

        if svc_resp.status_code >= 400 and urls_resp.status_code >= 400:
            return [], f"Taostats HTTP {svc_resp.status_code}: {svc_resp.text[:220]}", elapsed_ms

        rows: list[dict[str, Any]] = []
        spend_count = 0
        if svc_resp.status_code < 400:
            svc_json = svc_resp.json()
            svc_rows = svc_json.get("data", svc_json) if isinstance(svc_json, dict) else svc_json
            if isinstance(svc_rows, list):
                for item in svc_rows:
                    if isinstance(item, dict):
                        rows.append({"record_type": "gamma_spend", **item})
                        spend_count += 1

        url_count = 0
        if urls_resp.status_code < 400:
            urls_json = urls_resp.json()
            url_rows = urls_json.get("data", urls_json) if isinstance(urls_json, dict) else urls_json
            if isinstance(url_rows, list):
                for item in url_rows:
                    if isinstance(item, dict):
                        rows.append({"record_type": "service_url", **item})
                        url_count += 1

        return (
            rows,
            f"Fetched {spend_count} Gamma spend records and {url_count} published service URLs from Taostats.",
            elapsed_ms,
        )
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        return [], f"Taostats request failed: {exc}", elapsed_ms


def discover_via_bittensor_sdk(network: str = "finney") -> tuple[list[dict[str, Any]], str]:
    """Run native `bt.services.discover()` when Bittensor SDK (>=11.3.14) is installed."""
    try:
        import bittensor as bt
    except ImportError:
        return (
            [],
            "Optional `bittensor` package is not installed in this environment (install with `pip install bittensor>=11.3.14`). Use Finney Public RPC or Taostats Gamma Explorer above.",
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
