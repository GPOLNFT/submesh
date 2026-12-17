"""DeSearch / Datura (Bittensor Subnet 22) connector for live Web, X, and Reddit intelligence."""

from __future__ import annotations

import asyncio
import time
from typing import Any, Literal
from urllib.parse import urlparse

from config import SUBNET_REGISTRY
from pipeline.schemas import SearchSignal, SubnetTelemetry


def _clean_url(raw_url: Any) -> str:
    """Parse and validate HTTP(S) URL with a real hostname; return '' if invalid."""
    val = str(raw_url or "").strip()
    if not val or any(ch.isspace() for ch in val):
        return ""
    parsed = urlparse(val)
    if parsed.scheme not in {"http", "https"}:
        return ""
    host = parsed.hostname or ""
    if not host or ("." not in host and host != "localhost"):
        return ""
    return val


def normalize_desearch_payload(raw: Any) -> tuple[list[SearchSignal], float | None]:
    """Normalize desearch-py response (with optional metadata) into SearchSignals and cost_usd."""
    cost_usd: float | None = None
    payload = raw.model_dump() if hasattr(raw, "model_dump") else raw

    if isinstance(payload, dict) and "metadata" in payload and "data" in payload:
        meta = payload.get("metadata") or {}
        if isinstance(meta, dict) and isinstance(meta.get("cost_usd"), (int, float)):
            cost_usd = round(float(meta["cost_usd"]), 6)
        payload = payload.get("data")

    signals: list[SearchSignal] = []
    if isinstance(payload, dict):
        source_map: list[tuple[str, Literal["web", "x", "reddit"]]] = [
            ("search", "web"),
            ("web", "web"),
            ("organic", "web"),
            ("tweets", "x"),
            ("twitter", "x"),
            ("reddit", "reddit"),
            ("reddit_search", "reddit"),
        ]
        for key, source in source_map:
            items = payload.get(key)
            if not isinstance(items, list):
                continue
            for item in items[:4]:
                if not isinstance(item, dict):
                    continue
                title = str(item.get("title") or item.get("username") or item.get("author") or "Live Signal")
                url = _clean_url(item.get("link") or item.get("url"))
                published_at = str(
                    item.get("date") or item.get("created_at") or item.get("published_date") or ""
                ).strip()
                snippet = str(
                    item.get("snippet")
                    or item.get("text")
                    or item.get("description")
                    or item.get("body")
                    or ""
                ).strip()
                if snippet:
                    signals.append(
                        SearchSignal(
                            source=source,
                            title=title[:120],
                            url=url,
                            published_at=published_at[:40],
                            snippet=snippet[:360],
                        )
                    )

        summary_text = payload.get("completion") or payload.get("summary") or payload.get("text")
        if isinstance(summary_text, str) and summary_text.strip() and not signals:
            signals.append(
                SearchSignal(
                    source="web",
                    title="DeSearch Synthesis",
                    url="https://desearch.ai",
                    snippet=summary_text.strip()[:450],
                )
            )
    elif isinstance(payload, str) and payload.strip():
        signals.append(
            SearchSignal(
                source="web",
                title="DeSearch Live Summary",
                url="https://desearch.ai",
                snippet=payload.strip()[:450],
            )
        )

    return signals, cost_usd


async def _run_desearch_async(api_key: str, query: str, count: int) -> Any:
    """Execute async DeSearch query using desearch-py with usage cost metadata."""
    from desearch_py import Desearch

    async with Desearch(api_key=api_key) as client:
        return await client.ai_search(
            prompt=query,
            tools=["web", "twitter", "reddit"],
            count=count,
            include_metadata=True,
        )


def _simulated_signals(business_name: str, prompt: str) -> list[SearchSignal]:
    """Provide explicitly labeled offline demo signals ONLY when Demo Mode is selected."""
    topic = business_name.strip() or "target market"
    return [
        SearchSignal(
            source="web",
            title=f"[Demo Simulation] Market demand trends around {topic}",
            url="https://desearch.ai",
            published_at="demo-mode",
            snippet=(
                f"Simulated SN22 web signal: Buyers evaluating {topic} prioritize clear ROI, "
                f"verifiable proof, and reliable execution for: {prompt[:120]}."
            ),
        ),
        SearchSignal(
            source="x",
            title=f"[Demo Simulation] X chatter on {topic}",
            url="https://x.com",
            published_at="demo-mode",
            snippet=(
                "Simulated SN22 X signal: Teams complain about generic AI tools that fabricate "
                "claims without source citations or failover resilience."
            ),
        ),
        SearchSignal(
            source="reddit",
            title=f"[Demo Simulation] Reddit buyer pain points",
            url="https://reddit.com",
            published_at="demo-mode",
            snippet=(
                "Simulated SN22 Reddit signal: Lean teams ask for exportable decision briefs "
                "grounded in real competitor evidence."
            ),
        ),
    ]


def fetch_live_intelligence(
    business_name: str,
    prompt: str,
    api_key: str,
    *,
    execution_mode: Literal["live", "demo"] = "live",
    timeout_seconds: float = 35.0,
    count: int = 10,
) -> tuple[list[SearchSignal], SubnetTelemetry]:
    """Fetch real-time market signals from SN22 (DeSearch). Never fakes data in live mode."""
    spec = SUBNET_REGISTRY["desearch"]

    if execution_mode == "demo":
        return _simulated_signals(business_name, prompt), SubnetTelemetry(
            step_name="1. Live Market Intelligence",
            subnet_name=spec.name,
            netuid=spec.netuid,
            model_or_endpoint=spec.default_model,
            latency_ms=38.0,
            status="simulated",
            routing_path="primary",
            cost_usd=0.0,
            cost_status="actual",
            detail="Demo Simulation Mode selected explicitly by user.",
        )

    if not api_key:
        return [], SubnetTelemetry(
            step_name="1. Live Market Intelligence",
            subnet_name=spec.name,
            netuid=spec.netuid,
            model_or_endpoint=spec.default_model,
            latency_ms=0.0,
            status="error",
            routing_path="primary",
            cost_status="unknown",
            detail="DESEARCH_API_KEY missing in Live Mode. Add key or switch to Demo Mode.",
        )

    query = f"{business_name}: market competitors, user pain points, and trends for {prompt[:220]}"
    started = time.perf_counter()
    try:
        raw = asyncio.run(
            asyncio.wait_for(_run_desearch_async(api_key, query, count), timeout=timeout_seconds)
        )
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        signals, cost_usd = normalize_desearch_payload(raw)
        c_status = "actual" if cost_usd is not None else "unknown"
        if not signals:
            return [], SubnetTelemetry(
                step_name="1. Live Market Intelligence",
                subnet_name=spec.name,
                netuid=spec.netuid,
                model_or_endpoint=spec.default_model,
                latency_ms=elapsed_ms,
                status="error",
                routing_path="primary",
                cost_usd=cost_usd,
                cost_status=c_status,
                detail="SN22 returned zero verifiable signals for this query.",
            )

        return signals, SubnetTelemetry(
            step_name="1. Live Market Intelligence",
            subnet_name=spec.name,
            netuid=spec.netuid,
            model_or_endpoint=spec.default_model,
            latency_ms=elapsed_ms,
            status="live",
            routing_path="primary",
            cost_usd=cost_usd,
            cost_status=c_status,
            detail=f"Retrieved {len(signals)} verified web/social signals.",
        )
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        return [], SubnetTelemetry(
            step_name="1. Live Market Intelligence",
            subnet_name=spec.name,
            netuid=spec.netuid,
            model_or_endpoint=spec.default_model,
            latency_ms=elapsed_ms,
            status="error",
            routing_path="primary",
            detail=f"SN22 live call failed: {exc}",
        )
