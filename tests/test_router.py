"""Comprehensive unit tests for SubMesh routing, error handling, scoring, and exports."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import SUBNET_REGISTRY, SubnetSpec
from pipeline.report import render_html_report, render_markdown_report, render_pdf_report
from pipeline.schemas import CampaignRequest, SearchSignal
from pipeline.scoring import score_arena_strategy
from pipeline.workflow import run_submesh_pipeline
from subnets.corcel_media import generate_campaign_visual
from subnets.desearch_sn22 import fetch_live_intelligence, normalize_desearch_payload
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
