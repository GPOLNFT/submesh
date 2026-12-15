"""Comprehensive unit tests for SubMesh routing, error handling, scoring, and exports."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import sys
from pathlib import Path

import httpx
import pytest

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

from config import SUBNET_REGISTRY, SubnetSpec
from pipeline.report import render_html_report, render_markdown_report, render_pdf_report
from pipeline.schemas import CampaignRequest, SearchSignal, SubnetTelemetry
from pipeline.scoring import score_arena_strategy
from pipeline.workflow import _build_cost_summary, run_submesh_pipeline
from subnets.corcel_media import _demo_svg_preview, generate_campaign_visual
from subnets.desearch_sn22 import _clean_url, fetch_live_intelligence, normalize_desearch_payload
from subnets.gamma_discovery import fetch_chutes_live_models, fetch_finney_chain_status
from subnets.health import check_subnet_health
from subnets.openai_subnet import OpenAICallResult, SubnetCallError, call_openai_compatible_subnet
from subnets.router import MultiSubnetRouter, RouterExecutionError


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
