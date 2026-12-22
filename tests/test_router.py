"""Comprehensive unit tests for SubMesh routing, error handling, scoring, and exports."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import sys
from pathlib import Path

import httpx
import pytest
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure local .env API keys never leak into deterministic unit tests."""
    for env_name in (
        "DESEARCH_API_KEY",
        "SYBIL_API_KEY",
        "CHUTES_API_KEY",
        "HEYDITTO_API_KEY",
        "NINETEEN_API_KEY",
        "CORCEL_API_KEY",
        "TAOSTATS_API_KEY",
    ):
        monkeypatch.delenv(env_name, raising=False)

from config import LEGACY_CORCEL_SPEC, SUBNET_REGISTRY, SubnetSpec
from pipeline.report import render_html_report, render_markdown_report, render_pdf_report
from pipeline.schemas import CampaignBrief, CampaignRequest, SearchSignal, SubMeshRunResult, SubnetTelemetry
from pipeline.scoring import classify_signal_freshness, score_arena_strategy
from pipeline.workflow import _build_cost_summary, _reconcile_brief_cited_urls, run_submesh_pipeline
from subnets.corcel_media import _demo_svg_preview, generate_campaign_visual
from subnets.desearch_sn22 import _clean_url, fetch_live_intelligence, normalize_desearch_payload
from subnets.gamma_discovery import (
    fetch_chutes_live_models,
    fetch_finney_chain_status,
    fetch_gamma_services_via_taostats,
    fetch_sn19_blockmachine_status,
)
from subnets.health import SubnetHealthStatus, check_all_subnets_health, check_subnet_health, is_sn22_search_ready
from subnets.openai_subnet import OpenAICallResult, SubnetCallError, call_openai_compatible_subnet
from subnets.public_web import _is_anecdote_domain, clear_public_web_cache, fetch_public_web_signals
from subnets.router import MultiSubnetRouter, RouterExecutionError
from ui.components import status_pill


def _valid_brief_json(tag: str) -> str:
    return json.dumps(
        {
            "executive_summary": f"Summary from {tag}",
            "market_opportunities": ["Opportunity A"],
            "competitor_gaps": ["Gap B"],
            "positioning_statement": f"Positioning via {tag}",
            "target_personas": ["Founder"],
            "social_posts": ["Launch post 1"],
            "ad_angles": ["Angle 1"],
            "seven_day_plan": ["Day 1: Ship"],
            "cited_urls": ["https://example.com/signal"],
            "image_prompt": "Minimalist obsidian neural mesh hero",
        }
    )


def test_desearch_normalization_metadata_and_url_validation() -> None:
    raw = {
        "metadata": {"cost_usd": 0.0042},
        "data": {
            "web": [
                {
                    "title": "Market Trend Report",
                    "link": "https://example.com/report",
                    "date": "2026-12-07",
                    "snippet": "Remote teams want verifiable market intelligence.",
                },
                {
                    "title": "Invalid URL Item",
                    "link": "javascript:alert(1)",
                    "snippet": "Should keep snippet with blank sanitized URL.",
                },
            ],
            "tweets": [
                {
                    "username": "@builder",
                    "url": "https://x.com/builder/status/1",
                    "created_at": "2026-12-08",
                    "text": "Centralized AI tools hallucinate sources.",
                }
            ],
        },
    }
    signals, cost = normalize_desearch_payload(raw)
    assert cost == 0.0042
    assert len(signals) == 3
    assert signals[0].url == "https://example.com/report"
    assert signals[0].published_at == "2026-12-07"
    assert signals[1].url == ""
    assert signals[2].source == "x"


@pytest.mark.parametrize("status_code", [401, 429, 500])
def test_openai_subnet_http_errors(status_code: int) -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(status_code, json={"error": "boom"})
    )
    spec = SUBNET_REGISTRY["chutes"]
    with pytest.raises(SubnetCallError) as exc_info:
        call_openai_compatible_subnet(
            spec,
            "cpk_test",
            "sys",
            "usr",
            transport=transport,
        )
    assert str(status_code) in str(exc_info.value)


def test_openai_subnet_timeout_and_malformed_json() -> None:
    def raise_timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    spec = SUBNET_REGISTRY["nineteen"]
    with pytest.raises(SubnetCallError, match="timed out"):
        call_openai_compatible_subnet(
            spec,
            "key_test",
            "sys",
            "usr",
            transport=httpx.MockTransport(raise_timeout),
        )

    bad_json_transport = httpx.MockTransport(
        lambda request: httpx.Response(200, text="not-json-at-all")
    )
    with pytest.raises(SubnetCallError, match="invalid JSON"):
        call_openai_compatible_subnet(
            spec,
            "key_test",
            "sys",
            "usr",
            transport=bad_json_transport,
        )


def test_automatic_failover_routes_from_sn64_to_sn19() -> None:
    calls: list[int] = []

    def fake_caller(
        spec: SubnetSpec,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        timeout_seconds: float,
    ) -> OpenAICallResult:
        calls.append(spec.netuid)
        if spec.netuid == 64:
            raise SubnetCallError("Simulated SN64 timeout")
        return OpenAICallResult(_valid_brief_json("SN19"), 118.4, spec.default_model, tokens_used=320)

    router = MultiSubnetRouter(
        runtime_keys={"CHUTES_API_KEY": "test-chutes", "NINETEEN_API_KEY": "test-nineteen"},
        caller=fake_caller,
    )
    output, telemetry = router.run_with_fallback(
        step_name="2A. Synthesis",
        primary_key="chutes",
        system_prompt="sys",
        user_prompt="usr",
        simulated_builder=lambda: _valid_brief_json("SIM"),
        execution_mode="live",
    )

    assert calls == [64, 19]
    assert "SN19" in output
    assert telemetry[0].status == "error"
    assert telemetry[1].status == "fallback_live"
    assert telemetry[1].routing_path == "fallback"
    assert telemetry[1].tokens_used == 320


def test_both_subnets_failing_raises_in_live_mode() -> None:
    def failing_caller(
        spec: SubnetSpec,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        timeout_seconds: float,
    ) -> OpenAICallResult:
        raise SubnetCallError(f"SN{spec.netuid} down")

    router = MultiSubnetRouter(
        runtime_keys={"CHUTES_API_KEY": "k1", "NINETEEN_API_KEY": "k2"},
        caller=failing_caller,
    )
    with pytest.raises(RouterExecutionError, match="All inference subnets failed"):
        router.run_with_fallback(
            step_name="2A",
            primary_key="chutes",
            system_prompt="sys",
            user_prompt="usr",
            simulated_builder=lambda: _valid_brief_json("SIM"),
            execution_mode="live",
        )


def test_live_mode_never_fakes_signals_when_key_missing() -> None:
    signals, tel = fetch_live_intelligence(
        "SubMesh",
        "Build verifiable AI workflow",
        api_key="",
        execution_mode="live",
    )
    assert signals == []
    assert tel.status == "error"


def test_json_repair_retry_recovers_once_in_live_mode() -> None:
    attempts = {"count": 0}

    def retry_caller(
        spec: SubnetSpec,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        timeout_seconds: float,
    ) -> OpenAICallResult:
        attempts["count"] += 1
        if attempts["count"] == 1:
            return OpenAICallResult("{broken json", 50.0, spec.default_model)
        return OpenAICallResult(_valid_brief_json("REPAIRED"), 60.0, spec.default_model)

    router = MultiSubnetRouter(
        runtime_keys={"CHUTES_API_KEY": "k1"},
        caller=retry_caller,
    )
    req = CampaignRequest(
        business_name="SubMesh",
        prompt="Test automatic JSON repair retry in live mode.",
        execution_mode="live",
        allow_evidence_free=True,
        primary_llm_subnet="chutes",
        enable_arena=False,
        enable_visuals=False,
    )
    result = run_submesh_pipeline(req, runtime_keys={"CHUTES_API_KEY": "k1"}, router=router)

    assert attempts["count"] == 2
    assert result.brief is not None
    assert "REPAIRED" in result.brief.executive_summary


def test_corcel_visual_error_honestly_reported() -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(500, text="GPU offline"))
    asset, tel = generate_campaign_visual(
        "tech visual",
        api_key="corcel_key",
        execution_mode="live",
        transport=transport,
    )
    assert asset.status == "error"
    assert tel.status == "error"


def test_arena_scoring_and_pdf_html_markdown_exports() -> None:
    req = CampaignRequest(
        business_name="SubMesh Şölen <Test>",
        prompt="Build an evidence-backed multi-subnet AI decision engine for startups.",
        target_audience="indie founders",
        execution_mode="demo",
        enable_arena=True,
        enable_visuals=True,
    )
    result = run_submesh_pipeline(req, runtime_keys={})

    assert result.distinct_live_netuids == []
    assert result.brief is not None
    assert result.arena is not None
    assert result.arena.primary_score is not None
    assert result.arena.secondary_score is not None
    assert result.arena.recommended_winner

    # Direct scoring check: evidence-rich text outperforms generic hype
    signals = [
        SearchSignal(
            source="web",
            title="Competitor Gap",
            url="https://example.com/evidence",
            snippet="Founders struggle with unreliable single-model workflows.",
        )
    ]
    strong = score_arena_strategy(
        "SubMesh Şölen helps indie founders fix unreliable workflows (https://example.com/evidence). "
        "1) Launch benchmark\n2) Ship competitor gap audit\n3) Measure results.",
        req,
        signals,
    )
    weak = score_arena_strategy("Unlock the power of synergy to revolutionize today's fast-paced world!", req, signals)
    assert strong.total_score > weak.total_score

    md_doc = render_markdown_report(result)
    html_doc = render_html_report(result)
    pdf_bytes = render_pdf_report(result)

    assert "SubMesh Şölen <Test>" in md_doc
    assert "SubMesh Şölen &lt;Test&gt;" in html_doc
    assert pdf_bytes.startswith(b"%PDF-")


def test_url_parser_and_arena_anti_spoof_url_matching() -> None:
    assert _clean_url("https://desearch.ai/docs") == "https://desearch.ai/docs"
    assert _clean_url("http://nohost") == ""
    assert _clean_url("https://bad host.com/path") == ""
    assert _clean_url("ftp://example.com") == ""

    req = CampaignRequest(
        business_name="SubMesh",
        prompt="Test per-URL attribution without false http substring matching.",
        target_audience="founders",
    )
    sigs = [
        SearchSignal(source="web", title="Source 1", url="https://alpha.example.com/report", snippet="alpha insights"),
        SearchSignal(source="x", title="Source 2", url="https://beta.example.org/thread", snippet="beta insights"),
    ]
    unrelated_http = score_arena_strategy("Check https://unrelated.net for info.", req, sigs)
    both_cited = score_arena_strategy(
        "Use alpha insights at https://alpha.example.com/report and beta insights at https://beta.example.org/thread.",
        req,
        sigs,
    )
    assert "0/2 claim-aligned URLs" in unrelated_http.rationale
    assert "2/2 claim-aligned URLs" in both_cited.rationale
    assert both_cited.evidence_support > unrelated_http.evidence_support


def test_health_check_verifies_real_http_responses() -> None:
    assert check_subnet_health("chutes", runtime_keys={}).status == "no_key"

    ok = check_subnet_health(
        "chutes",
        runtime_keys={"CHUTES_API_KEY": "cpk_1"},
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"data": []})),
    )
    assert ok.status == "verified_live"
    assert ok.http_status == 200

    auth_err = check_subnet_health(
        "nineteen",
        runtime_keys={"NINETEEN_API_KEY": "bad"},
        transport=httpx.MockTransport(lambda req: httpx.Response(401, text="Unauthorized")),
    )
    assert auth_err.status == "auth_error"


def test_arena_excludes_errored_subnet_from_scoring() -> None:
    def one_sided_caller(
        spec: SubnetSpec,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        timeout_seconds: float,
    ) -> OpenAICallResult:
        if spec.netuid == 19:
            raise SubnetCallError("SN19 offline")
        if "ONLY valid JSON" in system_prompt:
            return OpenAICallResult(_valid_brief_json("SN64"), 80.0, spec.default_model)
        return OpenAICallResult(
            "Positioning for founders: solve competitor gap and launch 1) test 2) publish.",
            75.0,
            spec.default_model,
        )

    router = MultiSubnetRouter(
        runtime_keys={"CHUTES_API_KEY": "k1", "NINETEEN_API_KEY": "k2"},
        caller=one_sided_caller,
    )
    req = CampaignRequest(
        business_name="SubMesh",
        prompt="Verify Arena excludes errored subnet output.",
        execution_mode="live",
        allow_evidence_free=True,
        primary_llm_subnet="chutes",
        enable_arena=True,
        enable_visuals=False,
    )
    result = run_submesh_pipeline(req, runtime_keys={"CHUTES_API_KEY": "k1", "NINETEEN_API_KEY": "k2"}, router=router)
    assert result.arena is not None
    assert result.arena.primary_score is not None
    assert result.arena.secondary_score is None
    assert "Only SN64" in result.arena.recommended_winner
    assert any("Arena SN19" in err for err in result.errors)


def test_sn118_heyditto_visual_extraction_and_skip_web_search() -> None:
    fake_b64 = "aGVsbG9pbWFnZQ=="
    transport = httpx.MockTransport(
        lambda req: httpx.Response(
            200,
            json={
                "choices": [{"message": {"role": "assistant", "content": f"![Generated](data:image/jpeg;base64,{fake_b64})"}}],
                "usage": {"total_tokens": 2150, "cost": 0.0025},
            },
        )
    )
    asset, tel = generate_campaign_visual(
        "minimalist tech visual",
        api_key="",
        heyditto_api_key="ditto_mcp_test",
        execution_mode="live",
        transport=transport,
    )
    assert asset.status == "live"
    assert asset.image_b64 == fake_b64
    assert tel.netuid == 118 and tel.cost_status == "actual" and tel.cost_usd == 0.0025

    def ok_caller(spec: SubnetSpec, api_key: str, system_prompt: str, user_prompt: str, timeout_seconds: float) -> OpenAICallResult:
        return OpenAICallResult(_valid_brief_json("SN4"), 55.0, spec.default_model)

    router = MultiSubnetRouter(runtime_keys={"SYBIL_API_KEY": "hub_1"}, caller=ok_caller)
    req = CampaignRequest(
        business_name="SubMesh",
        prompt="Run live AI without SN22 web search cleanly.",
        execution_mode="live",
        skip_web_search=True,
        allow_evidence_free=True,
        primary_llm_subnet="sybil",
        enable_arena=False,
        enable_visuals=False,
    )
    res = run_submesh_pipeline(req, runtime_keys={"SYBIL_API_KEY": "hub_1"}, router=router)
    assert res.errors == []
    assert res.brief is not None
    assert res.telemetry[0].status == "skipped"


def test_p0_evidence_guard_blocks_ungrounded_live_synthesis_and_tracks_unknown_cost() -> None:
    req = CampaignRequest(
        business_name="SubMesh",
        prompt="Ensure live mode blocks synthesis when SN22 fails without override.",
        execution_mode="live",
        allow_evidence_free=False,
        enable_arena=True,
        enable_visuals=False,
    )
    result = run_submesh_pipeline(req, runtime_keys={"CHUTES_API_KEY": "k1"})
    assert result.evidence_status == "unavailable"
    assert result.brief is None
    assert result.arena is None
    assert any("Synthesis halted" in err for err in result.errors)
    assert result.cost_summary.actual_calls == 0


def test_cost_summary_separates_actual_and_unknown_costs() -> None:
    def ok_caller(
        spec: SubnetSpec,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        timeout_seconds: float,
    ) -> OpenAICallResult:
        return OpenAICallResult(_valid_brief_json("SN64"), 55.0, spec.default_model, tokens_used=200)

    router = MultiSubnetRouter(runtime_keys={"CHUTES_API_KEY": "k1"}, caller=ok_caller)
    req = CampaignRequest(
        business_name="SubMesh",
        prompt="Check unknown cost accounting label in live mode.",
        execution_mode="live",
        allow_evidence_free=True,
        enable_arena=False,
        enable_visuals=False,
    )
    result = run_submesh_pipeline(req, runtime_keys={"CHUTES_API_KEY": "k1"}, router=router)
    assert result.cost_summary.unknown_calls == 1
    assert "unknown" in result.cost_summary.display_label()


def test_real_date_freshness_claim_alignment_3way_cost_svg_xss_and_ungrounded_exports() -> None:
    ref_now = datetime(2026, 12, 14, tzinfo=timezone.utc)
    req = CampaignRequest(
        business_name="SubMesh",
        prompt="Verify real date age scoring and claim alignment.",
        target_audience="founders",
        execution_mode="live",
        allow_evidence_free=True,
        enable_arena=False,
        enable_visuals=False,
    )
    recent_sig = SearchSignal(
        source="web",
        title="Fresh Report",
        url="https://fresh.example.com/2026",
        published_at="2026-12-01",
        snippet="Founders need reliable telemetry.",
    )
    future_sig = SearchSignal(
        source="web",
        title="Future Bogus",
        url="https://future.example.com/2099",
        published_at="2099-01-01",
        snippet="Future placeholder.",
    )
    stale_sig = SearchSignal(
        source="web",
        title="Old Report",
        url="https://old.example.com/2021",
        published_at="2021-01-01",
        snippet="Founders need reliable telemetry.",
    )

    aligned_fresh = score_arena_strategy(
        "Founders need reliable telemetry per https://fresh.example.com/2026.",
        req,
        [recent_sig],
        now_utc=ref_now,
    )
    unaligned_url = score_arena_strategy(
        "Totally unrelated pizza recipe at https://fresh.example.com/2026.",
        req,
        [recent_sig],
        now_utc=ref_now,
    )
    future_only = score_arena_strategy(
        "Future placeholder at https://future.example.com/2099.",
        req,
        [future_sig],
        now_utc=ref_now,
    )
    stale_only = score_arena_strategy(
        "Founders need reliable telemetry per https://old.example.com/2021.",
        req,
        [stale_sig],
        now_utc=ref_now,
    )
    assert aligned_fresh.evidence_support > unaligned_url.evidence_support
    assert aligned_fresh.evidence_support > stale_only.evidence_support
    assert "future-dated ignored" in future_only.freshness_note

    # 3-way cost accounting
    summary = _build_cost_summary(
        [
            SubnetTelemetry(step_name="s1", subnet_name="A", netuid=22, model_or_endpoint="m", latency_ms=10.0, status="live", routing_path="primary", cost_usd=0.0042, cost_status="actual"),
            SubnetTelemetry(step_name="s2", subnet_name="B", netuid=64, model_or_endpoint="m", latency_ms=10.0, status="live", routing_path="primary", cost_usd=0.0015, cost_status="estimated"),
            SubnetTelemetry(step_name="s3", subnet_name="C", netuid=19, model_or_endpoint="m", latency_ms=10.0, status="live", routing_path="primary", cost_usd=None, cost_status="unknown"),
        ]
    )
    assert summary.actual_calls == 1 and summary.estimated_calls == 1 and summary.unknown_calls == 1
    label = summary.display_label()
    assert "actual" in label and "est." in label and "1 unknown" in label

    # SVG XSS escaping
    svg = _demo_svg_preview('<script>alert("xss")</script>')
    assert "<script>" not in svg
    assert "&lt;script&gt;" in svg

    # UNGROUNDED warning in Markdown, HTML, and PDF exports
    def ok_caller(spec: SubnetSpec, api_key: str, system_prompt: str, user_prompt: str, timeout_seconds: float) -> OpenAICallResult:
        return OpenAICallResult(_valid_brief_json("SN64"), 55.0, spec.default_model)

    router = MultiSubnetRouter(runtime_keys={"CHUTES_API_KEY": "k1"}, caller=ok_caller)
    ungrounded_res = run_submesh_pipeline(req, runtime_keys={"CHUTES_API_KEY": "k1"}, router=router)
    assert ungrounded_res.evidence_status == "unavailable"
    assert "UNGROUNDED" in render_markdown_report(ungrounded_res)
    assert "UNGROUNDED" in render_html_report(ungrounded_res)
    assert render_pdf_report(ungrounded_res).startswith(b"%PDF-")


def test_keyless_finney_rpc_and_chutes_catalog() -> None:
    def rpc_handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content.decode("utf-8"))
        method = body["method"]
        if method == "system_chain":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": "Bittensor"})
        if method == "chain_getHeader":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 2, "result": {"number": "0x9440a0"}})
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 3, "result": {"peers": 24, "isSyncing": False}})

    info, msg, _ = fetch_finney_chain_status(transport=httpx.MockTransport(rpc_handler))
    assert info["chain"] == "Bittensor"
    assert info["block_number"] == 0x9440A0
    assert info["peers"] == 24
    assert "Finney" in msg

    cat_transport = httpx.MockTransport(
        lambda req: httpx.Response(
            200,
            json={"data": [{"id": "Qwen/Qwen3.8-27B-TEE", "owned_by": "chutes"}]},
        )
    )
    rows, cat_msg, _ = fetch_chutes_live_models(transport=cat_transport)
    assert len(rows) == 1
    assert rows[0]["Model ID"] == "Qwen/Qwen3.8-27B-TEE"
    assert "Subnet 64" in cat_msg


def test_desearch_balance_health_check_and_parallel_ping() -> None:
    assert "corcel" not in SUBNET_REGISTRY
    assert LEGACY_CORCEL_SPEC.netuid == 18

    zero_bal = check_subnet_health(
        "desearch",
        runtime_keys={"DESEARCH_API_KEY": "dsr_test"},
        transport=httpx.MockTransport(
            lambda req: httpx.Response(200, json={"balance_usd": 0.0, "currency": "USD"})
        ),
    )
    assert zero_bal.status == "no_balance"
    assert zero_bal.balance_usd == 0.0

    funded = check_subnet_health(
        "desearch",
        runtime_keys={"DESEARCH_API_KEY": "dsr_test"},
        transport=httpx.MockTransport(
            lambda req: httpx.Response(200, json={"balance_usd": 12.5, "currency": "USD"})
        ),
    )
    assert funded.status == "verified_live"
    assert funded.balance_usd == 12.5

    all_statuses = check_all_subnets_health(runtime_keys={})
    assert [s.key for s in all_statuses] == [*SUBNET_REGISTRY.keys(), "taostats"]


def test_chutes_estimated_cost_and_three_hop_failover() -> None:
    transport = httpx.MockTransport(
        lambda req: httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Estimated output"}}],
                "usage": {"prompt_tokens": 1000, "completion_tokens": 500, "total_tokens": 1500},
            },
        )
    )
    spec = SUBNET_REGISTRY["chutes"]
    call_res = call_openai_compatible_subnet(
        spec,
        "cpk_test",
        "sys",
        "usr",
        transport=transport,
        pricing_rates=(0.032, 0.117),
    )
    assert call_res.cost_status == "estimated"
    assert call_res.cost_usd == pytest.approx(0.000091, abs=1e-6)

    seen: list[int] = []

    def three_hop_caller(
        spec_arg: SubnetSpec,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        timeout_seconds: float,
    ) -> OpenAICallResult:
        seen.append(spec_arg.netuid)
        if spec_arg.netuid in (4, 118):
            raise SubnetCallError(f"SN{spec_arg.netuid} rate limited")
        return OpenAICallResult("Third hop succeeded", 42.0, spec_arg.default_model, cost_status="estimated", cost_usd=0.0001)

    router = MultiSubnetRouter(
        runtime_keys={"SYBIL_API_KEY": "k4", "HEYDITTO_API_KEY": "k118", "CHUTES_API_KEY": "k64"},
        caller=three_hop_caller,
    )
    assert router.can_run_live_arena() is True
    out_text, tel = router.run_with_fallback(
        "synthesize",
        "sybil",
        "sys",
        "usr",
        simulated_builder=lambda: "sim",
    )
    assert out_text == "Third hop succeeded"
    assert seen == [4, 118, 64]
    assert [t.status for t in tel] == ["error", "error", "fallback_live"]


def test_live_arena_requires_two_configured_keys() -> None:
    def single_caller(
        spec: SubnetSpec,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        timeout_seconds: float,
    ) -> OpenAICallResult:
        return OpenAICallResult(_valid_brief_json("SN4"), 30.0, spec.default_model)

    router = MultiSubnetRouter(runtime_keys={"SYBIL_API_KEY": "hub_only"}, caller=single_caller)
    assert router.can_run_live_arena() is False

    req = CampaignRequest(
        business_name="SubMesh",
        prompt="Verify single key skips Arena instead of forcing unconfigured error.",
        execution_mode="live",
        skip_web_search=True,
        allow_evidence_free=True,
        primary_llm_subnet="sybil",
        enable_arena=True,
        enable_visuals=False,
    )
    result = run_submesh_pipeline(req, runtime_keys={"SYBIL_API_KEY": "hub_only"}, router=router)
    assert result.brief is not None
    assert result.arena is None
    assert result.errors == []


def test_taostats_gamma_services_service_urls_and_desearch_model() -> None:
    def gamma_handler(req: httpx.Request) -> httpx.Response:
        if "service-urls" in str(req.url):
            return httpx.Response(
                200,
                json={"data": [{"netuid": 64, "url": "https://llm.chutes.ai", "status": "active"}]},
            )
        return httpx.Response(
            200,
            json={"data": [{"netuid": 4, "name": "Sybil Hub", "request_count": 1200}]},
        )

    rows, msg, _ = fetch_gamma_services_via_taostats("tao_test", transport=httpx.MockTransport(gamma_handler))
    assert any(r.get("record_type") == "gamma_spend" for r in rows)
    assert any(r.get("record_type") == "service_url" for r in rows)
    assert len(rows) == 2
    assert "1 published service URLs" in msg

    class FakeDesearchResponse(BaseModel):
        metadata: dict[str, float]
        data: dict[str, list[dict[str, str]]]
        miner_link_scores: dict[str, str] = {}

    model_payload = FakeDesearchResponse(
        metadata={"cost_usd": 0.0021},
        data={"web": [{"title": "SDK Model Hit", "link": "https://example.org/sdk", "snippet": "Typed response"}]},
    )
    signals, sdk_cost = normalize_desearch_payload(model_payload)
    assert len(signals) == 1
    assert signals[0].title == "SDK Model Hit"
    assert sdk_cost == 0.0021


def test_full_exports_showcase_fixture_and_pills() -> None:
    assert "sm-pill-cyan" in status_pill("cyan", "Evidence Ready")
    assert "sm-pill-violet" in status_pill("violet", "Key Set")

    showcase_path = Path(__file__).resolve().parent.parent / "data" / "showcase_run.json"
    showcase = SubMeshRunResult.model_validate_json(showcase_path.read_text(encoding="utf-8"))
    assert showcase.evidence_status == "verified_live"
    assert len(showcase.signals) == 6
    assert all(s.url.startswith("https://") for s in showcase.signals)
    assert all("devblogs." not in s.url for s in showcase.signals)
    assert all(s.category in {"commercial", "oss", "community"} for s in showcase.signals)
    assert set(showcase.brief.cited_urls).issubset({s.url for s in showcase.signals})
    assert set(showcase.brief.cited_urls).isdisjoint(set(showcase.brief.related_urls))
    assert (set(showcase.brief.cited_urls) | set(showcase.brief.related_urls)).issubset({s.url for s in showcase.signals})
    assert len(showcase.brief.cited_urls) == 6
    assert showcase.brief.related_urls == []
    assert showcase.arena.recommended_winner == "SN4 (Sybil Hub (Targon))"
    assert all(datetime.strptime(s.published_at, "%Y-%m-%d") >= datetime(2025, 6, 1) for s in showcase.signals)
    assert showcase.distinct_live_netuids == [4, 118]
    assert showcase.chain_anchor is not None and showcase.chain_anchor.netuid == 19 and showcase.chain_anchor.status == "live"
    assert showcase.brief is not None
    assert showcase.arena is not None
    assert showcase.arena.primary_score is not None and showcase.arena.primary_score.evidence_support > 0
    assert showcase.arena.secondary_score is not None and showcase.arena.secondary_score.evidence_support > 0
    assert showcase.request.budget_note == "Seed launch · $1,000/mo"

    md_doc = render_markdown_report(showcase)
    html_doc = render_html_report(showcase)
    pdf_bytes = render_pdf_report(showcase)

    assert "UNGROUNDED" not in md_doc
    assert "UNGROUNDED" not in html_doc
    assert "Chain Anchor:** SN19" in md_doc
    assert "Target Personas" in md_doc
    assert "Cited Evidence URLs" in md_doc
    assert "Related Verified Sources" not in md_doc
    assert "Subnet Arena" in md_doc
    assert "Generated At:" in md_doc
    assert "Target Personas" in html_doc
    assert "Cited Evidence URLs" in html_doc
    assert "Related Verified Sources" not in html_doc
    assert "Subnet Arena" in html_doc
    assert pdf_bytes.startswith(b"%PDF-")


def test_auto_sn22_readiness_only_allows_verified_live() -> None:
    assert is_sn22_search_ready({}, runtime_keys={}) == (False, None)

    for status_name in ("no_balance", "auth_error", "offline"):
        probed = SubnetHealthStatus(
            key="desearch",
            name="DeSearch / Datura",
            netuid=22,
            status=status_name,  # type: ignore[arg-type]
            check_type="balance_check",
            checked_at="2026-12-20 00:00:00 UTC",
        )
        ready, out = is_sn22_search_ready({}, {"DESEARCH_API_KEY": "k"}, probe_fn=lambda _: probed)
        assert ready is False
        assert out is not None and out.status == status_name

    live_probe = SubnetHealthStatus(
        key="desearch",
        name="DeSearch / Datura",
        netuid=22,
        status="verified_live",
        check_type="balance_check",
        balance_usd=5.0,
        checked_at="2026-12-20 00:00:00 UTC",
    )
    ready_live, out_live = is_sn22_search_ready({}, {"DESEARCH_API_KEY": "k"}, probe_fn=lambda _: live_probe)
    assert ready_live is True
    assert out_live is not None and out_live.balance_usd == 5.0


def test_public_web_fallback_and_sn19_blockmachine_free_rpc() -> None:
    clear_public_web_cache()
    assert _is_anecdote_domain("https://devblogs.microsoft.com/oldnewthing/2026") is True
    assert _is_anecdote_domain("https://auxx.ai") is False

    ref_now = datetime(2026, 12, 20, tzinfo=timezone.utc)
    web_calls = {"count": 0}

    def web_handler(req: httpx.Request) -> httpx.Response:
        web_calls["count"] += 1
        if "algolia" in str(req.url):
            return httpx.Response(
                200,
                json={
                    "hits": [
                        {
                            "title": "Customer Support Triage &#x27;Benchmark&#x27;",
                            "url": "https://news.example.com/triage",
                            "created_at": "2026-12-10T10:00:00Z",
                            "points": 42,
                            "num_comments": 12,
                        },
                        {
                            "title": "Customer Support Story on Blog",
                            "url": "https://devblogs.microsoft.com/oldnewthing/support",
                            "created_at": "2026-12-15T10:00:00Z",
                            "points": 120,
                            "num_comments": 30,
                        },
                        {
                            "title": "Ancient Support Thread",
                            "url": "https://old.example.com/2018",
                            "created_at": "2018-01-01T10:00:00Z",
                            "points": 99,
                            "num_comments": 20,
                        },
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "full_name": "acme/open-triage",
                        "html_url": "https://github.com/acme/open-triage",
                        "pushed_at": "2026-12-18T12:00:00Z",
                        "stargazers_count": 320,
                        "description": "Open customer support routing triage tool.",
                    },
                    {
                        "full_name": "acme/dead-site-repo",
                        "html_url": "https://blocked.example.com/403",
                        "pushed_at": "2026-12-18T12:00:00Z",
                        "stargazers_count": 500,
                        "description": "Customer support triage tool on blocked domain.",
                    },
                    {
                        "full_name": "acme/unrelated-kit",
                        "html_url": "https://github.com/acme/unrelated-kit",
                        "pushed_at": "2026-12-19T12:00:00Z",
                        "stargazers_count": 900,
                        "description": "Random unrelated template repository.",
                    },
                ]
            },
        )

    def reach_handler(req: httpx.Request) -> httpx.Response:
        if "blocked.example.com" in str(req.url):
            return httpx.Response(403, text="Forbidden")
        return httpx.Response(200, text="OK")

    sigs, _, msg = fetch_public_web_signals(
        "PulseDesk AI",
        "B2B customer support triage assistant",
        now_utc=ref_now,
        verify_urls=True,
        use_cache=True,
        transport=httpx.MockTransport(web_handler),
        reachability_transport=httpx.MockTransport(reach_handler),
    )
    assert len(sigs) == 2
    assert sigs[0].title == "Customer Support Triage 'Benchmark'"
    assert sigs[0].category in {"community", "commercial"}
    assert sigs[1].category == "oss"
    assert [s.url for s in sigs] == ["https://news.example.com/triage", "https://github.com/acme/open-triage"]
    assert "2 fresh HTTP-verified web sources" in msg

    calls_after_first = web_calls["count"]
    cached_sigs, _, cached_msg = fetch_public_web_signals(
        "PulseDesk AI",
        "B2B customer support triage assistant",
        now_utc=ref_now,
        verify_urls=True,
        use_cache=True,
        transport=httpx.MockTransport(web_handler),
        reachability_transport=httpx.MockTransport(reach_handler),
    )
    assert len(cached_sigs) == 2
    assert web_calls["count"] == calls_after_first
    assert "cached fresh HTTP-verified" in cached_msg
    clear_public_web_cache()

    def sn19_handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content.decode("utf-8"))
        if body["method"] == "system_chain":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": "Bittensor"})
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 2, "result": {"number": "0x950648"}})

    bm_info, bm_msg, _ = fetch_sn19_blockmachine_status(transport=httpx.MockTransport(sn19_handler))
    assert bm_info["block_number"] == 0x950648
    assert "SN19 Blockmachine" in bm_msg

    free_nineteen = check_subnet_health("nineteen", runtime_keys={}, transport=httpx.MockTransport(sn19_handler))
    assert free_nineteen.status == "verified_live"
    assert "free JSON-RPC" in free_nineteen.detail


def test_openai_subnet_empty_completion_retry_recovers() -> None:
    attempts = {"count": 0}

    def retry_handler(req: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] == 1:
            return httpx.Response(200, json={"choices": [{"message": {"content": ""}}]})
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Recovered strategy text"}}],
                "usage": {"total_tokens": 120, "cost": 0.0002},
            },
        )

    res = call_openai_compatible_subnet(
        SUBNET_REGISTRY["heyditto"],
        "ditto_test",
        "sys",
        "usr",
        transport=httpx.MockTransport(retry_handler),
    )
    assert attempts["count"] == 2
    assert res.text == "Recovered strategy text"
    assert res.cost_status == "actual"


def test_openai_subnet_malformed_json_and_timeout_retry_recovers() -> None:
    json_attempts = {"count": 0}

    def malformed_json_handler(req: httpx.Request) -> httpx.Response:
        json_attempts["count"] += 1
        if json_attempts["count"] == 1:
            return httpx.Response(200, content=b"{truncated-json")
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Recovered after invalid JSON"}}],
                "usage": {"total_tokens": 90, "cost": 0.0001},
            },
        )

    res_json = call_openai_compatible_subnet(
        SUBNET_REGISTRY["heyditto"],
        "ditto_test",
        "sys",
        "usr",
        transport=httpx.MockTransport(malformed_json_handler),
    )
    assert json_attempts["count"] == 2
    assert res_json.text == "Recovered after invalid JSON"

    timeout_attempts = {"count": 0}

    def timeout_handler(req: httpx.Request) -> httpx.Response:
        timeout_attempts["count"] += 1
        if timeout_attempts["count"] == 1:
            raise httpx.ReadTimeout("transient read timeout", request=req)
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Recovered after timeout"}}],
                "usage": {"total_tokens": 95},
            },
        )

    res_timeout = call_openai_compatible_subnet(
        SUBNET_REGISTRY["sybil"],
        "sybil_test",
        "sys",
        "usr",
        transport=httpx.MockTransport(timeout_handler),
    )
    assert timeout_attempts["count"] == 2
    assert res_timeout.text == "Recovered after timeout"


def test_cited_urls_integrity_and_arena_unverified_url_penalty() -> None:
    req = CampaignRequest(
        business_name="PulseDesk AI",
        prompt="B2B support routing",
        target_audience="SaaS support leads",
        execution_mode="demo",
    )
    sigs = [
        SearchSignal(
            source="web",
            category="commercial",
            title="Auxx.ai Customer Support CRM",
            url="https://auxx.ai",
            published_at="2026-12-10",
            snippet="Customer support routing CRM for lean teams.",
        ),
        SearchSignal(
            source="web",
            category="commercial",
            title="HeyDeacon Support SDK",
            url="https://heydeacon.com",
            published_at="2026-12-12",
            snippet="AI customer support triage assistant.",
        ),
    ]
    raw_brief = CampaignBrief(
        executive_summary="Summary",
        positioning_statement="Positioning",
        cited_urls=[
            "https://www.producthunt.com/products/hallucinated",
            "https://auxx.ai",
        ],
        image_prompt="Clean obsidian tech hero visual",
    )
    cleaned = _reconcile_brief_cited_urls(raw_brief, sigs)
    assert cleaned.cited_urls == ["https://auxx.ai"]
    assert cleaned.related_urls == []
    assert set(cleaned.cited_urls).isdisjoint(set(cleaned.related_urls))

    all_fake = raw_brief.model_copy(update={"cited_urls": ["https://www.producthunt.com/products/hallucinated"]})
    backfilled = _reconcile_brief_cited_urls(all_fake, sigs)
    assert backfilled.cited_urls == []
    assert backfilled.related_urls == ["https://auxx.ai", "https://heydeacon.com"]
    assert set(backfilled.cited_urls).isdisjoint(set(backfilled.related_urls))
    empty_clean = _reconcile_brief_cited_urls(raw_brief, [])
    assert empty_clean.cited_urls == [] and empty_clean.related_urls == []

    from datetime import timedelta

    ref = datetime(2026, 12, 20, tzinfo=timezone.utc)
    for days, expected in [
        (30, "VERY FRESH"),
        (31, "RECENT"),
        (90, "RECENT"),
        (91, "AGING"),
        (180, "AGING"),
        (181, "HISTORICAL"),
        (540, "HISTORICAL"),
        (541, "STALE / UNDATED"),
    ]:
        date_str = (ref - timedelta(days=days)).strftime("%Y-%m-%d")
        assert classify_signal_freshness(date_str, now_utc=ref)[0] == expected

    for invalid_date in ("", "n/a", "demo-mode", "not-a-date", "2027-01-15"):
        assert classify_signal_freshness(invalid_date, now_utc=ref)[0] == "STALE / UNDATED"

    base_text = (
        "1) PulseDesk AI targets SaaS support leads using customer support routing from https://auxx.ai.\n"
        "2) Ship triage assistant benchmark at https://heydeacon.com."
    )
    with_hallucinated = base_text + "\n3) Also check https://invented-domain.example.com/fake-report."
    clean_score = score_arena_strategy(base_text, req, sigs, now_utc=datetime(2026, 12, 20, tzinfo=timezone.utc))
    penalized_score = score_arena_strategy(with_hallucinated, req, sigs, now_utc=datetime(2026, 12, 20, tzinfo=timezone.utc))
    assert "unverified URLs" in penalized_score.rationale
    assert penalized_score.evidence_support < clean_score.evidence_support
