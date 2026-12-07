"""DeSearch / Datura (Bittensor Subnet 22) connector for live Web, X, and Reddit intelligence."""

from __future__ import annotations

import asyncio
import time
from typing import Any

from config import SUBNET_REGISTRY
from pipeline.schemas import SearchSignal, SubnetTelemetry


def _extract_signals_from_payload(raw: Any) -> list[SearchSignal]:
    """Normalize varied desearch-py response shapes into SearchSignal items."""
    signals: list[SearchSignal] = []

    if isinstance(raw, dict):
        # Check common keys returned by DeSearch ai_search across web / tweets / reddit
        source_map = [
            ("search", "web"),
            ("web", "web"),
            ("organic", "web"),
            ("tweets", "x"),
            ("twitter", "x"),
            ("reddit", "reddit"),
            ("reddit_search", "reddit"),
        ]
        for key, source in source_map:
            items = raw.get(key)
            if not isinstance(items, list):
                continue
            for item in items[:4]:
                if not isinstance(item, dict):
                    continue
                title = str(item.get("title") or item.get("username") or item.get("author") or "Live Signal")
                url = str(item.get("link") or item.get("url") or "")
                snippet = str(
                    item.get("snippet")
                    or item.get("text")
                    or item.get("description")
                    or item.get("body")
                    or ""
                ).strip()
                if snippet:
                    signals.append(SearchSignal(source=source, title=title[:120], url=url, snippet=snippet[:360]))

        summary_text = raw.get("completion") or raw.get("summary") or raw.get("text")
        if isinstance(summary_text, str) and summary_text.strip() and not signals:
            signals.append(
                SearchSignal(
                    source="web",
                    title="DeSearch AI Synthesis",
                    url="https://desearch.ai",
                    snippet=summary_text.strip()[:450],
                )
            )
    elif isinstance(raw, str) and raw.strip():
        signals.append(
            SearchSignal(
                source="web",
                title="DeSearch Live Summary",
                url="https://desearch.ai",
                snippet=raw.strip()[:450],
            )
        )

    return signals


async def _run_desearch_async(api_key: str, query: str, count: int) -> Any:
    """Execute async DeSearch query using the official desearch-py SDK."""
    from desearch_py import Desearch

    async with Desearch(api_key=api_key) as client:
        return await client.ai_search(
            prompt=query,
            tools=["web", "twitter", "reddit"],
            count=count,
        )


def _simulated_signals(business_name: str, prompt: str) -> list[SearchSignal]:
    """Provide clearly labeled offline demo signals when DESEARCH_API_KEY is not set."""
    topic = business_name.strip() or "target market"
    return [
        SearchSignal(
            source="web",
            title=f"[Demo Simulation] Market demand trends around {topic}",
            url="https://desearch.ai",
            snippet=(
                f"Simulated SN22 web signal: Buyers evaluating {topic} prioritize clear ROI, "
                f"transparent pricing, and fast onboarding for: {prompt[:120]}."
            ),
        ),
        SearchSignal(
            source="x",
            title=f"[Demo Simulation] X/Twitter founder chatter on {topic}",
            url="https://x.com",
            snippet=(
                "Simulated SN22 X signal: Users complain about generic AI tools that lack "
                "verifiable data sources and failover reliability."
            ),
        ),
        SearchSignal(
            source="reddit",
            title=f"[Demo Simulation] Reddit community pain points",
            url="https://reddit.com",
            snippet=(
                "Simulated SN22 Reddit signal: Lean teams ask for exportable campaign briefs "
                "grounded in real competitor evidence rather than boilerplate copy."
            ),
        ),
    ]


def fetch_live_intelligence(
    business_name: str,
    prompt: str,
    api_key: str,
    *,
    timeout_seconds: float = 35.0,
    count: int = 5,
) -> tuple[list[SearchSignal], SubnetTelemetry]:
    """Fetch real-time market signals from Bittensor Subnet 22 (DeSearch)."""
    spec = SUBNET_REGISTRY["desearch"]
    if not api_key:
        return _simulated_signals(business_name, prompt), SubnetTelemetry(
            step_name="1. Live Market Intelligence",
            subnet_name=spec.name,
            netuid=spec.netuid,
            model_or_endpoint=spec.default_model,
            latency_ms=42.0,
            status="simulated",
            routing_path="primary",
            detail="DESEARCH_API_KEY not configured — running labeled Demo Simulation Mode.",
        )

    query = f"{business_name}: market competitors, user pain points, and trends for {prompt[:220]}"
    started = time.perf_counter()
    try:
        raw = asyncio.run(
            asyncio.wait_for(_run_desearch_async(api_key, query, count), timeout=timeout_seconds)
        )
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        payload = raw.model_dump() if hasattr(raw, "model_dump") else raw
        signals = _extract_signals_from_payload(payload)
        if not signals:
            signals = [
                SearchSignal(
                    source="web",
                    title="DeSearch Raw Response",
                    url="https://desearch.ai",
                    snippet=str(payload)[:400],
                )
            ]
        return signals, SubnetTelemetry(
            step_name="1. Live Market Intelligence",
            subnet_name=spec.name,
            netuid=spec.netuid,
            model_or_endpoint=spec.default_model,
            latency_ms=elapsed_ms,
            status="live",
            routing_path="primary",
            detail=f"Retrieved {len(signals)} live web/social signals.",
        )
    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
        return _simulated_signals(business_name, prompt), SubnetTelemetry(
            step_name="1. Live Market Intelligence",
            subnet_name=spec.name,
            netuid=spec.netuid,
            model_or_endpoint=spec.default_model,
            latency_ms=elapsed_ms,
            status="error",
            routing_path="primary",
            detail=f"SN22 live call failed ({exc}); fell back to demo signals.",
        )
