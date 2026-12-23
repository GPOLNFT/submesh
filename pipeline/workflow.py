"""End-to-end Evidence-to-Action multi-subnet workflow with P0 evidence guard and telemetry."""

from __future__ import annotations

import json
import re
import time
from typing import Callable, Literal

from config import get_api_key
from pipeline.schemas import (
    CampaignBrief,
    CampaignRequest,
    CostSummary,
    SearchSignal,
    SubMeshRunResult,
    SubnetTelemetry,
)
from pipeline.scoring import _signal_url_matched, score_arena_strategy
from subnets.corcel_media import generate_campaign_visual
from subnets.desearch_sn22 import fetch_live_intelligence
from subnets.gamma_discovery import fetch_chutes_live_models, fetch_sn19_blockmachine_status
from subnets.public_web import fetch_public_web_signals
from subnets.router import MultiSubnetRouter, RouterExecutionError

SYSTEM_SYNTHESIS_PROMPT = (
    "You are a senior market intelligence strategist synthesizing live market evidence into an "
    "Evidence-to-Action brief. Cite real URLs from the provided signals inside cited_urls. "
    "Return ONLY valid JSON matching this exact schema: "
    '{"executive_summary": str, "market_opportunities": [str], "competitor_gaps": [str], '
    '"positioning_statement": str, "target_personas": [str], "social_posts": [str], '
    '"ad_angles": [str], "seven_day_plan": [str], "cited_urls": [str], "image_prompt": str}.'
)

SYSTEM_ARENA_PROMPT = (
    "You are a strategic go-to-market advisor. Using the live market evidence below, produce: "
    "1) Core positioning & competitor gap, 2) 3 concrete launch actions for the target audience, "
    "and 3) Cite the supporting evidence URLs/sources explicitly."
)


def _simulated_brief_json(req: CampaignRequest, signals: list[SearchSignal]) -> str:
    """Build deterministic demo JSON strictly for Demo Simulation Mode."""
    signal_note = signals[0].snippet[:120] if signals else req.prompt[:120]
    urls = [s.url for s in signals if s.url]
    brief = CampaignBrief(
        executive_summary=(
            f"[Demo Simulation] {req.business_name} targets {req.target_audience} with an "
            f"evidence-backed decision brief. Signal focus: {signal_note}"
        ),
        market_opportunities=[
            "Demand for transparent, verifiable AI outputs over black-box SaaS wrappers.",
            "Teams want live X/Reddit/Web evidence baked directly into strategic decisions.",
            "Multi-subnet routing eliminates single-provider downtime and vendor lock-in.",
        ],
        competitor_gaps=[
            "Centralized tools rely on stale model weights without live community evidence.",
            "No visibility into underlying model latency, routing failover, or source provenance.",
        ],
        positioning_statement=(
            f"For {req.target_audience}, {req.business_name} delivers evidence-backed decisions "
            f"routed across independent Bittensor subnets."
        ),
        target_personas=[
            "Lean Startup Founder — needs fast, evidence-backed go-to-market execution.",
            "AI Product Lead — requires verifiable sources and failover resilience.",
        ],
        social_posts=[
            f"Stop guessing your strategy. {req.business_name} gathers live Web + X + Reddit evidence before recommending a move.",
            f"Why depend on one model? {req.business_name} compares independent Bittensor subnets side-by-side.",
        ],
        ad_angles=[
            "Evidence to Action: Decisions grounded in real-time buyer pain points.",
            "Always-On Subnet Routing: Automatic SN64 <-> SN19 failover.",
        ],
        seven_day_plan=[
            "Day 1: Audit competitor gaps surfaced from live SN22 signals.",
            "Day 2: Ship landing page anchored on the winning Arena positioning.",
            "Day 3: Launch interactive walkthrough highlighting transparent telemetry.",
            "Day 4: Engage target users on X and Reddit around validated pain points.",
            "Day 5: Run A/B tests across the top two ad angles.",
            "Day 6: Publish early customer proof brief.",
            "Day 7: Re-run SN22 intelligence refresh and refine priorities.",
        ],
        cited_urls=urls,
        image_prompt=(
            f"Clean obsidian and cyan editorial tech visual for {req.business_name}, "
            "interconnected neural mesh nodes, studio lighting, minimalist command center aesthetic"
        ),
    )
    return brief.model_dump_json()


def _reconcile_brief_cited_urls(brief: CampaignBrief, signals: list[SearchSignal]) -> CampaignBrief:
    """Keep verified direct citations in cited_urls; place un-cited backup signals in related_urls."""
    if not signals:
        return brief.model_copy(update={"cited_urls": [], "related_urls": []})

    verified_urls: list[str] = []
    seen: set[str] = set()
    for raw_cited in brief.cited_urls:
        raw_lower = str(raw_cited).strip().lower()
        for sig in signals:
            if sig.url and sig.url not in seen and _signal_url_matched(sig.url, raw_lower):
                verified_urls.append(sig.url)
                seen.add(sig.url)
                break

    if verified_urls:
        return brief.model_copy(update={"cited_urls": verified_urls, "related_urls": []})

    related_urls: list[str] = []
    for sig in signals:
        if sig.url and sig.url not in seen:
            related_urls.append(sig.url)
            seen.add(sig.url)
        if len(related_urls) >= 4:
            break

    return brief.model_copy(update={"cited_urls": [], "related_urls": related_urls})


def _resolve_arena_winner_label(
    primary_netuid: int,
    primary_subnet: str,
    p_total: float,
    secondary_netuid: int,
    secondary_subnet: str,
    s_total: float,
) -> str:
    """Resolve Arena winner label, enforcing a 1.5-point Near-Tie margin."""
    if p_total >= 0 and s_total >= 0:
        if round(abs(p_total - s_total), 4) <= 1.5:
            return (
                f"Near-Tie (SN{primary_netuid} {p_total:.1f} vs "
                f"SN{secondary_netuid} {s_total:.1f} within 1.5 pts)"
            )
        return (
            f"SN{primary_netuid} ({primary_subnet})"
            if p_total > s_total
            else f"SN{secondary_netuid} ({secondary_subnet})"
        )
    if p_total >= 0:
        return f"Only SN{primary_netuid} ({primary_subnet}) succeeded"
    if s_total >= 0:
        return f"Only SN{secondary_netuid} ({secondary_subnet}) succeeded"
    return ""


def _parse_brief_strict(raw_text: str) -> CampaignBrief:
    """Parse and Pydantic-validate LLM JSON output; raises ValueError on invalid structure."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(0)

    data = json.loads(cleaned)
    return CampaignBrief.model_validate(data)


def _build_cost_summary(telemetry: list[SubnetTelemetry]) -> CostSummary:
    """Aggregate Actual, Estimated, and Unknown-cost subnet calls separately."""
    actual_usd = 0.0
    actual_calls = 0
    estimated_usd = 0.0
    estimated_calls = 0
    unknown_calls = 0
    for t in telemetry:
        if t.status in {"error", "skipped"}:
            continue
        if t.cost_status == "actual" and t.cost_usd is not None:
            actual_usd += t.cost_usd
            actual_calls += 1
        elif t.cost_status == "estimated" and t.cost_usd is not None:
            estimated_usd += t.cost_usd
            estimated_calls += 1
        else:
            unknown_calls += 1
    return CostSummary(
        actual_usd=round(actual_usd, 6),
        actual_calls=actual_calls,
        estimated_usd=round(estimated_usd, 6),
        estimated_calls=estimated_calls,
        unknown_calls=unknown_calls,
    )


def run_submesh_pipeline(
    req: CampaignRequest,
    *,
    runtime_keys: dict[str, str] | None = None,
    router: MultiSubnetRouter | None = None,
    progress_cb: Callable[[str], None] | None = None,
) -> SubMeshRunResult:
    """Execute the complete multi-subnet workflow with P0 evidence guard & cost accounting."""
    started = time.perf_counter()
    keys = runtime_keys or {}
    active_router = router or MultiSubnetRouter(runtime_keys=keys)
    telemetry: list[SubnetTelemetry] = []
    errors: list[str] = []

    def _notify(msg: str) -> None:
        if progress_cb:
            progress_cb(msg)

    # Stage 1: Live Intelligence (SN22 DeSearch + Zero-Cost Public Web Fallback)
    if req.skip_web_search and req.execution_mode == "live":
        _notify("Stage 1/3 — Checking live market sources...")
        signals = []
        sn22_tel = SubnetTelemetry(
            step_name="1A. SN22 Web Intelligence",
            subnet_name="DeSearch / Datura",
            netuid=22,
            model_or_endpoint="ai_search (skipped)",
            latency_ms=0.0,
            status="skipped",
            routing_path="primary",
            cost_usd=0.0,
            cost_status="actual",
            detail="Skipped paid SN22 search.",
        )
        telemetry.append(sn22_tel)
        evidence_status = "unavailable"
        if req.allow_public_web_fallback:
            pub_signals, pub_ms, pub_msg = fetch_public_web_signals(
                req.business_name,
                req.prompt,
                timeout_seconds=min(req.timeout_seconds, 12.0),
            )
            signals = pub_signals
            telemetry.append(
                SubnetTelemetry(
                    step_name="1B. Live Public Web Proof",
                    subnet_name="Public Web Index (HN + GitHub)",
                    netuid=0,
                    model_or_endpoint="hn.algolia + api.github ($0.00)",
                    latency_ms=pub_ms,
                    status="live" if pub_signals else "error",
                    routing_path="fallback",
                    cost_usd=0.0,
                    cost_status="actual",
                    detail=pub_msg,
                )
            )
            if pub_signals:
                evidence_status = "verified_live"
    else:
        _notify("Stage 1/3 — Gathering live Web, X & Reddit evidence (SN22: DeSearch)...")
        desearch_key = get_api_key("DESEARCH_API_KEY", keys)
        signals, sn22_tel = fetch_live_intelligence(
            req.business_name,
            req.prompt,
            desearch_key,
            execution_mode=req.execution_mode,
            timeout_seconds=req.timeout_seconds,
        )
        telemetry.append(sn22_tel)

        if req.execution_mode == "demo":
            evidence_status = "simulated"
        elif sn22_tel.status == "live" and signals:
            evidence_status = "verified_live"
        elif req.allow_public_web_fallback:
            _notify("Stage 1B — SN22 unavailable/unfunded; switching to zero-cost Live Public Web Proof...")
            pub_signals, pub_ms, pub_msg = fetch_public_web_signals(
                req.business_name,
                req.prompt,
                timeout_seconds=min(req.timeout_seconds, 12.0),
            )
            telemetry.append(
                SubnetTelemetry(
                    step_name="1B. Live Public Web Fallback",
                    subnet_name="Public Web Index (HN + GitHub)",
                    netuid=0,
                    model_or_endpoint="hn.algolia + api.github ($0.00)",
                    latency_ms=pub_ms,
                    status="fallback_live" if pub_signals else "error",
                    routing_path="fallback",
                    cost_usd=0.0,
                    cost_status="actual",
                    detail=pub_msg,
                )
            )
            if pub_signals:
                signals = pub_signals
                evidence_status = "verified_live"
            else:
                evidence_status = "unavailable"
                if sn22_tel.status == "error":
                    errors.append(sn22_tel.detail)
        else:
            evidence_status = "unavailable"
            if sn22_tel.status == "error":
                errors.append(sn22_tel.detail)

        # P0 Guard: in Live Mode, halt synthesis when live evidence is unavailable unless explicitly overridden
        if req.execution_mode == "live" and evidence_status == "unavailable" and not req.allow_evidence_free:
            errors.append(
                "Synthesis halted: Live SN22 evidence is unavailable (if SN22 returned 402 Payment Required, your DeSearch account has $0.00 credit). Use 'Live AI & Visuals (SN4 + SN118)', click Continue below, or enable 'Allow Evidence-Free Analysis'."
            )
            total_ms = round((time.perf_counter() - started) * 1000.0, 1)
            return SubMeshRunResult(
                request=req,
                evidence_status=evidence_status,
                signals=[],
                brief=None,
                arena=None,
                visual=None,
                telemetry=telemetry,
                errors=errors,
                total_latency_ms=total_ms,
                cost_summary=_build_cost_summary(telemetry),
                distinct_live_netuids=[],
            )

    # Stage 2A: Strategy Synthesis + 1-shot JSON Repair Retry
    _notify(f"Stage 2/3 — Synthesizing strategy brief (Primary: {req.primary_llm_subnet})...")
    signals_context = (
        "\n".join(
            f"- [{s.source.upper()}] {s.title} ({s.url or 'no-url'} | {s.published_at or 'n/a'}): {s.snippet}"
            for s in signals
        )
        or "EVIDENCE UNAVAILABLE — state clearly that no live sources were available."
    )
    user_prompt = (
        f"Business/Product: {req.business_name}\n"
        f"Goal & Context: {req.prompt}\n"
        f"Target Audience: {req.target_audience}\n"
        f"Budget/Stage: {req.budget_note}\n\n"
        f"Live Market Signals (SN22):\n{signals_context}"
    )

    brief: CampaignBrief | None = None
    try:
        raw_brief_text, synth_tel = active_router.run_with_fallback(
            step_name="2A. Strategy & Decision Synthesis",
            primary_key=req.primary_llm_subnet,
            system_prompt=SYSTEM_SYNTHESIS_PROMPT,
            user_prompt=user_prompt,
            simulated_builder=lambda: _simulated_brief_json(req, signals),
            execution_mode=req.execution_mode,
            timeout_seconds=req.timeout_seconds,
        )
        telemetry.extend(synth_tel)

        try:
            brief = _parse_brief_strict(raw_brief_text)
        except Exception as parse_err:
            if req.execution_mode == "demo":
                brief = _parse_brief_strict(_simulated_brief_json(req, signals))
            else:
                _notify("Stage 2A — Invalid JSON from subnet, attempting 1 automatic repair retry...")
                repair_prompt = (
                    f"Your previous JSON output failed schema validation ({parse_err}). "
                    f"Fix it and return ONLY valid JSON matching the schema.\n\nPrevious output:\n{raw_brief_text[:1500]}"
                )
                repaired_text, repair_tel = active_router.run_with_fallback(
                    step_name="2A-Retry. JSON Schema Repair",
                    primary_key=req.primary_llm_subnet,
                    system_prompt=SYSTEM_SYNTHESIS_PROMPT,
                    user_prompt=repair_prompt,
                    simulated_builder=lambda: _simulated_brief_json(req, signals),
                    execution_mode=req.execution_mode,
                    timeout_seconds=req.timeout_seconds,
                )
                telemetry.extend(repair_tel)
                try:
                    brief = _parse_brief_strict(repaired_text)
                except Exception as retry_err:
                    errors.append(f"Synthesis JSON invalid after retry: {retry_err}")
        if brief is not None:
            brief = _reconcile_brief_cited_urls(brief, signals)
    except RouterExecutionError as exc:
        errors.append(str(exc))

    # Stage 2B: Parallel Subnet Arena + Transparent Quality Scoring + Error Propagation
    arena_result = None
    if req.enable_arena:
        if req.execution_mode == "live" and not active_router.can_run_live_arena():
            _notify("Stage 2B — Skipping Subnet Arena (requires 2+ configured inference subnet keys in Live mode)...")
        else:
            _notify("Stage 2B — Running parallel Subnet Arena & scoring...")
            pos_hint = brief.positioning_statement if brief else req.prompt[:180]
            arena_prompt = (
                f"Product: {req.business_name}\n"
                f"Positioning Hint: {pos_hint}\n"
                f"Audience: {req.target_audience}\n"
                f"Live Evidence:\n{signals_context}"
            )
            sim_a = (
                f"[Demo Simulation — Primary] 1) Positioning for {req.business_name} targeting {req.target_audience}: "
                f"solve competitor gap around verifiable live data ({signals[0].url if signals else 'https://desearch.ai'}).\n"
                "2) Launch benchmark brief & run A/B test.\n3) Measure conversion over 7 days."
            )
            sim_b = (
                f"[Demo Simulation — Challenger] 1) Target {req.target_audience} pain points via rapid experimentation.\n"
                "2) Ship transparent telemetry scorecard.\n3) Publish weekly evidence updates."
            )
            arena_result, arena_tel = active_router.run_arena(
                task_label="Evidence-to-Action Strategy Comparison",
                primary_key=req.primary_llm_subnet,
                system_prompt=SYSTEM_ARENA_PROMPT,
                user_prompt=arena_prompt,
                simulated_a=sim_a,
                simulated_b=sim_b,
                execution_mode=req.execution_mode,
                timeout_seconds=req.timeout_seconds,
            )
            telemetry.extend(arena_tel)

            for t in arena_tel:
                if t.status == "error":
                    errors.append(f"Arena SN{t.netuid} ({t.subnet_name}) failed: {t.detail}")

            if arena_result.primary_status in {"live", "simulated"}:
                arena_result.primary_score = score_arena_strategy(arena_result.primary_output, req, signals)
            if arena_result.secondary_status in {"live", "simulated"}:
                arena_result.secondary_score = score_arena_strategy(arena_result.secondary_output, req, signals)

            p_total = arena_result.primary_score.total_score if arena_result.primary_score else -1.0
            s_total = arena_result.secondary_score.total_score if arena_result.secondary_score else -1.0
            arena_result.recommended_winner = _resolve_arena_winner_label(
                arena_result.primary_netuid,
                arena_result.primary_subnet,
                p_total,
                arena_result.secondary_netuid,
                arena_result.secondary_subnet,
                s_total,
            )

    # Stage 3: Generative Visual Asset (SN118 HeyDitto / Legacy Corcel)
    visual_asset = None
    if req.enable_visuals:
        _notify("Stage 3/3 — Generating campaign hero visual (SN118 HeyDitto)...")
        corcel_key = get_api_key("CORCEL_API_KEY", keys)
        heyditto_key = get_api_key("HEYDITTO_API_KEY", keys)
        img_prompt = (
            brief.image_prompt
            if brief
            else f"Clean modern tech command center hero visual for {req.business_name}"
        )
        visual_asset, visual_tel = generate_campaign_visual(
            img_prompt,
            corcel_key,
            heyditto_api_key=heyditto_key,
            execution_mode=req.execution_mode,
            timeout_seconds=max(req.timeout_seconds, 45.0),
        )
        telemetry.append(visual_tel)
        if visual_tel.status == "error":
            errors.append(visual_tel.detail)

    # Stage 3B: Free-Tier Bittensor SN19 Chain Anchor (Blockmachine JSON-RPC — tracked separately from AI subnets)
    chain_anchor_tel: SubnetTelemetry | None = None
    if req.execution_mode == "live" and req.verify_chain_anchor:
        bm_info, bm_msg, bm_ms = fetch_sn19_blockmachine_status(timeout_seconds=6.0)
        chain_anchor_tel = SubnetTelemetry(
            step_name="3B. Chain Anchor (SN19 Blockmachine RPC)",
            subnet_name="SN19 Blockmachine RPC",
            netuid=19,
            model_or_endpoint="rpc.blockmachine.io (free tier)",
            latency_ms=bm_ms,
            status="live" if bm_info else "error",
            routing_path="discovery",
            cost_usd=0.0,
            cost_status="actual",
            detail=bm_msg,
        )
        telemetry.append(chain_anchor_tel)

    # Stage 3C: Keyless SN64 Chutes Live Model & Pricing Catalog Discovery
    sn64_summary = ""
    if req.execution_mode == "live":
        cat_rows, cat_msg, cat_ms = fetch_chutes_live_models(timeout_seconds=min(req.timeout_seconds, 8.0))
        if cat_rows:
            sample = cat_rows[0]
            sn64_summary = f"{len(cat_rows)} live models (e.g., {sample.get('Model ID', '')} at {sample.get('Pricing (USD)', 'n/a')})"
        telemetry.append(
            SubnetTelemetry(
                step_name="3C. SN64 Model & Pricing Catalog",
                subnet_name="SN64 Chutes Catalog",
                netuid=64,
                model_or_endpoint="llm.chutes.ai/v1/models (keyless)",
                latency_ms=cat_ms,
                status="live" if cat_rows else "error",
                routing_path="discovery",
                cost_usd=0.0,
                cost_status="actual",
                detail=sn64_summary or cat_msg,
            )
        )

    total_ms = round((time.perf_counter() - started) * 1000.0, 1)
    distinct_live = sorted(
        {
            t.netuid
            for t in telemetry
            if t.netuid > 0 and t.routing_path != "discovery" and t.status in {"live", "fallback_live"}
        }
    )

    return SubMeshRunResult(
        request=req,
        evidence_status=evidence_status,
        signals=signals,
        brief=brief,
        arena=arena_result,
        visual=visual_asset,
        telemetry=telemetry,
        errors=errors,
        total_latency_ms=total_ms,
        cost_summary=_build_cost_summary(telemetry),
        distinct_live_netuids=distinct_live,
        chain_anchor=chain_anchor_tel,
        sn64_catalog_summary=sn64_summary,
    )
