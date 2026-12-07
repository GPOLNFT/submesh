"""End-to-end 3-stage multi-subnet campaign workflow for SubMesh."""

from __future__ import annotations

import json
import re
import time
from typing import Callable

from config import get_api_key
from pipeline.schemas import (
    CampaignBrief,
    CampaignRequest,
    SearchSignal,
    SubMeshRunResult,
    SubnetTelemetry,
)
from subnets.corcel_media import generate_campaign_visual
from subnets.desearch_sn22 import fetch_live_intelligence
from subnets.router import MultiSubnetRouter

SYSTEM_SYNTHESIS_PROMPT = (
    "You are a senior product strategist synthesizing live market signals into an actionable campaign brief. "
    "Return ONLY valid JSON matching this exact schema: "
    '{"executive_summary": str, "market_opportunities": [str], "competitor_gaps": [str], '
    '"positioning_statement": str, "target_personas": [str], "social_posts": [str], '
    '"ad_angles": [str], "seven_day_plan": [str], "image_prompt": str}.'
)

SYSTEM_ARENA_PROMPT = (
    "You are a conversion copywriter. Write 3 crisp, high-impact launch hooks (one-line headline + "
    "one-line value proposition each) grounded in the provided market context."
)


def _simulated_brief_json(req: CampaignRequest, signals: list[SearchSignal]) -> str:
    """Build deterministic demo JSON when no live inference subnet key is configured."""
    signal_note = signals[0].snippet[:120] if signals else req.prompt[:120]
    brief = CampaignBrief(
        executive_summary=(
            f"[Demo Simulation] {req.business_name} targets {req.target_audience} with a "
            f"decentralized intelligence-backed launch strategy. Signal focus: {signal_note}"
        ),
        market_opportunities=[
            "Growing demand for transparent, verifiable AI outputs over black-box SaaS wrappers.",
            "Teams want live social/web proof baked directly into campaign messaging.",
            "Multi-provider resilience avoids single-vendor rate limits and downtime.",
        ],
        competitor_gaps=[
            "Most alternatives rely on static model weights without live X/Reddit market signals.",
            "No visibility into underlying model latency, routing failover, or provenance.",
        ],
        positioning_statement=(
            f"For {req.target_audience}, {req.business_name} delivers verifiable, multi-subnet AI "
            f"outcomes instead of generic single-model guesswork."
        ),
        target_personas=[
            "Lean Startup Founder — needs fast, evidence-backed go-to-market execution.",
            "Growth / Web3 Marketer — wants live social trends translated into ready-to-run copy.",
        ],
        social_posts=[
            f"Stop guessing your launch messaging. {req.business_name} pulls live Web + X + Reddit signals before writing a single word.",
            f"Why trust one AI endpoint when {req.business_name} routes across decentralized Bittensor intelligence with automatic failover?",
            f"Built for {req.target_audience}: faster launches, verifiable provenance, zero lock-in.",
        ],
        ad_angles=[
            "Proof Over Hype: Campaigns grounded in real-time community pain points.",
            "Always-On AI Routing: Automatic cross-subnet failover when latency spikes.",
            "From Prompt to Exportable Brief in Under 30 Seconds.",
        ],
        seven_day_plan=[
            "Day 1: Publish live market benchmark thread based on SN22 insights.",
            "Day 2: Launch product landing page with core positioning statement.",
            "Day 3: Release short demo walkthrough highlighting telemetry & failover.",
            "Day 4: Engage niche communities on X and Reddit around competitor gaps.",
            "Day 5: Run A/B ad creative test using top two ad angles.",
            "Day 6: Share customer/early-tester case study brief.",
            "Day 7: Review conversion metrics and re-run SN22 signal refresh.",
        ],
        image_prompt=(
            f"Clean modern editorial tech product hero visual for {req.business_name}, "
            "luminous neural mesh nodes on deep slate background, minimalist studio lighting, high contrast"
        ),
    )
    return brief.model_dump_json()


def _parse_brief_json(raw_text: str, req: CampaignRequest, signals: list[SearchSignal]) -> CampaignBrief:
    """Parse LLM JSON output safely, stripping markdown fences if present."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(0)

    try:
        data = json.loads(cleaned)
        return CampaignBrief.model_validate(data)
    except Exception:
        # Preserve raw model prose inside executive_summary if JSON structure drifted
        fallback = CampaignBrief.model_validate_json(_simulated_brief_json(req, signals))
        fallback.executive_summary = raw_text[:1200].strip()
        return fallback


def run_submesh_pipeline(
    req: CampaignRequest,
    *,
    runtime_keys: dict[str, str] | None = None,
    router: MultiSubnetRouter | None = None,
    progress_cb: Callable[[str], None] | None = None,
) -> SubMeshRunResult:
    """Execute the complete multi-subnet SubMesh workflow and collect telemetry."""
    started = time.perf_counter()
    keys = runtime_keys or {}
    active_router = router or MultiSubnetRouter(runtime_keys=keys)
    telemetry: list[SubnetTelemetry] = []

    def _notify(msg: str) -> None:
        if progress_cb:
            progress_cb(msg)

    # Stage 1: Live Intelligence (SN22 DeSearch)
    _notify("Stage 1/3 — Fetching live Web, X & Reddit signals (Subnet 22: DeSearch)...")
    desearch_key = get_api_key("DESEARCH_API_KEY", keys)
    signals, sn22_tel = fetch_live_intelligence(
        req.business_name,
        req.prompt,
        desearch_key,
        timeout_seconds=req.timeout_seconds,
    )
    telemetry.append(sn22_tel)

    # Stage 2A: Strategy Synthesis with Automatic Failover (SN64 <-> SN19)
    _notify(f"Stage 2/3 — Synthesizing strategy via Multi-Subnet Router (Primary: {req.primary_llm_subnet})...")
    signals_context = "\n".join(f"- [{s.source.upper()}] {s.title}: {s.snippet}" for s in signals)
    user_prompt = (
        f"Business/Product: {req.business_name}\n"
        f"Goal & Context: {req.prompt}\n"
        f"Target Audience: {req.target_audience}\n"
        f"Budget/Stage: {req.budget_note}\n\n"
        f"Live Market Signals (SN22):\n{signals_context}"
    )

    raw_brief_text, synth_tel = active_router.run_with_fallback(
        step_name="2A. Strategy & Campaign Synthesis",
        primary_key=req.primary_llm_subnet,
        system_prompt=SYSTEM_SYNTHESIS_PROMPT,
        user_prompt=user_prompt,
        simulated_builder=lambda: _simulated_brief_json(req, signals),
        timeout_seconds=req.timeout_seconds,
    )
    telemetry.extend(synth_tel)
    brief = _parse_brief_json(raw_brief_text, req, signals)

    # Stage 2B: Optional Subnet Arena Side-by-Side Comparison (SN64 vs SN19)
    arena_result = None
    if req.enable_arena:
        _notify("Stage 2B — Running parallel Subnet Arena comparison (SN64 vs SN19)...")
        arena_prompt = (
            f"Product: {req.business_name}\n"
            f"Positioning: {brief.positioning_statement}\n"
            f"Audience: {req.target_audience}\n"
            f"Top Signal: {signals[0].snippet if signals else req.prompt}"
        )
        sim_a = (
            f"[Demo Simulation — Primary] 1) Built on live signals, not stale weights.\n"
            f"2) {req.business_name}: Evidence-backed launches for {req.target_audience}.\n"
            "3) Zero lock-in, automatic cross-subnet resilience."
        )
        sim_b = (
            f"[Demo Simulation — Challenger] 1) Real-time X & Reddit intel meets rapid execution.\n"
            f"2) Launch {req.business_name} in minutes with verifiable subnet telemetry.\n"
            "3) Faster iteration across decentralized AI."
        )
        arena_result, arena_tel = active_router.run_arena(
            task_label="Launch Hook Generation",
            primary_key=req.primary_llm_subnet,
            system_prompt=SYSTEM_ARENA_PROMPT,
            user_prompt=arena_prompt,
            simulated_a=sim_a,
            simulated_b=sim_b,
            timeout_seconds=req.timeout_seconds,
        )
        telemetry.extend(arena_tel)

    # Stage 3: Generative Visual Asset (Corcel / SN18)
    visual_asset = None
    if req.enable_visuals:
        _notify("Stage 3/3 — Generating campaign hero visual (Corcel / SN18)...")
        corcel_key = get_api_key("CORCEL_API_KEY", keys)
        visual_asset, visual_tel = generate_campaign_visual(
            brief.image_prompt,
            corcel_key,
            timeout_seconds=max(req.timeout_seconds, 45.0),
        )
        telemetry.append(visual_tel)

    total_ms = round((time.perf_counter() - started) * 1000.0, 1)
    distinct_live = sorted(
        {t.netuid for t in telemetry if t.status in {"live", "fallback_live"}}
    )

    return SubMeshRunResult(
        request=req,
        signals=signals,
        brief=brief,
        arena=arena_result,
        visual=visual_asset,
        telemetry=telemetry,
        total_latency_ms=total_ms,
        distinct_live_netuids=distinct_live,
    )
