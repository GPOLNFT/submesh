"""Deterministic invariant, schema, scoring, and export tests for SubMesh."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config import SUBNET_REGISTRY, get_api_key
from pipeline.report import render_html_report, render_markdown_report, render_pdf_report
from pipeline.schemas import (
    CampaignBrief,
    CampaignRequest,
    CostSummary,
    SearchSignal,
    SubMeshRunResult,
    SubnetTelemetry,
)
from pipeline.scoring import classify_signal_freshness, score_arena_strategy
from pipeline.workflow import (
    _build_cost_summary,
    _reconcile_brief_cited_urls,
    _resolve_arena_winner_label,
    run_submesh_pipeline,
)
from subnets.desearch_sn22 import _clean_url
from subnets.router import MultiSubnetRouter
from ui.components import status_pill


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in (
        "DESEARCH_API_KEY",
        "SYBIL_API_KEY",
        "CHUTES_API_KEY",
        "HEYDITTO_API_KEY",
        "NINETEEN_API_KEY",
        "TAOSTATS_API_KEY",
    ):
        monkeypatch.delenv(key, raising=False)


def _sample_req(mode: str = "demo") -> CampaignRequest:
    return CampaignRequest(
        business_name="PulseDesk AI",
        prompt="B2B support routing and triage assistant",
        target_audience="SaaS support leads",
        budget_note="Seed launch $1,000/mo",
        execution_mode=mode,
    )


def _sample_signals() -> list[SearchSignal]:
    return [
        SearchSignal(
            source="web",
            category="commercial",
            title="Auxx.ai Customer Support CRM",
            url="https://auxx.ai",
            published_at="2026-12-10",
            snippet="Customer support routing CRM for lean SaaS teams.",
        ),
        SearchSignal(
            source="web",
            category="oss",
            title="GitHub: acme/open-triage (320 stars)",
            url="https://github.com/acme/open-triage",
            published_at="2026-11-20",
            snippet="Open-source customer support ticket triage pipeline.",
        ),
    ]


def test_registry_has_expected_active_subnets() -> None:
    assert {"desearch", "sybil", "heyditto", "chutes", "nineteen"}.issubset(SUBNET_REGISTRY.keys())
    assert SUBNET_REGISTRY["desearch"].netuid == 22
    assert SUBNET_REGISTRY["sybil"].netuid == 4
    assert SUBNET_REGISTRY["heyditto"].netuid == 118
    assert SUBNET_REGISTRY["chutes"].netuid == 64
    assert SUBNET_REGISTRY["nineteen"].netuid == 19


def test_get_api_key_prefers_runtime_over_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYBIL_API_KEY", "env_key")
    assert get_api_key("SYBIL_API_KEY") == "env_key"
    assert get_api_key("SYBIL_API_KEY", {"SYBIL_API_KEY": "runtime_key"}) == "runtime_key"
    assert get_api_key("SYBIL_API_KEY", {"SYBIL_API_KEY": "  spaced  "}) == "spaced"


@pytest.mark.parametrize(
    "raw_url,expected",
    [
        ("https://auxx.ai", "https://auxx.ai"),
        ("http://example.com/path", "http://example.com/path"),
        ("javascript:alert(1)", ""),
        ("data:text/html,<script>alert(1)</script>", ""),
        ("ftp://files.example.com/a", ""),
        ("not-a-url", ""),
        ("", ""),
    ],
)
def test_clean_url_rejects_unsafe_schemes(raw_url: str, expected: str) -> None:
    assert _clean_url(raw_url) == expected


@pytest.mark.parametrize(
    "days_old,expected_label,expected_tone",
    [
        (0, "VERY FRESH", "cyan"),
        (15, "VERY FRESH", "cyan"),
        (30, "VERY FRESH", "cyan"),
        (31, "RECENT", "cyan"),
        (90, "RECENT", "cyan"),
        (91, "AGING", "fallback_live"),
        (180, "AGING", "fallback_live"),
        (181, "HISTORICAL", "simulated"),
        (540, "HISTORICAL", "simulated"),
        (541, "STALE / UNDATED", "error"),
    ],
)
def test_freshness_tier_classification_exact_days(
    days_old: int, expected_label: str, expected_tone: str
) -> None:
    ref = datetime(2026, 12, 20, tzinfo=timezone.utc)
    date_str = (ref - timedelta(days=days_old)).strftime("%Y-%m-%d")
    label, tone = classify_signal_freshness(date_str, now_utc=ref)
    assert label == expected_label
    assert tone == expected_tone


@pytest.mark.parametrize("bad_date", ["", " ", "n/a", "NONE", "demo-mode", "2026/99/99", "2027-02-01"])
def test_freshness_tier_rejects_invalid_and_future_dates(bad_date: str) -> None:
    ref = datetime(2026, 12, 20, tzinfo=timezone.utc)
    label, tone = classify_signal_freshness(bad_date, now_utc=ref)
    assert label == "STALE / UNDATED"
    assert tone == "error"


def test_arena_scoring_bounds_and_sum_invariant() -> None:
    req = _sample_req()
    sigs = _sample_signals()
    ref = datetime(2026, 12, 20, tzinfo=timezone.utc)
    text = (
        "1) PulseDesk AI targets SaaS support leads with customer support routing via https://auxx.ai.\n"
        "2) Launch open-source triage benchmark from https://github.com/acme/open-triage.\n"
        "3) Test and measure conversion gap over 7 days."
    )
    score = score_arena_strategy(text, req, sigs, now_utc=ref)
    assert 0.0 <= score.evidence_support <= 30.0
    assert 0.0 <= score.problem_solving <= 25.0
    assert 0.0 <= score.actionability <= 20.0
    assert 0.0 <= score.audience_fit <= 15.0
    assert 0.0 <= score.originality <= 10.0
    expected_total = round(
        score.evidence_support
        + score.problem_solving
        + score.actionability
        + score.audience_fit
        + score.originality,
        1,
    )
    assert abs(score.total_score - expected_total) <= 0.3


def test_arena_boilerplate_reduces_originality() -> None:
    req = _sample_req()
    sigs = _sample_signals()
    clean = score_arena_strategy("1) Target SaaS support leads using direct triage routing.", req, sigs)
    hype = score_arena_strategy(
        "In today's fast-paced world, unlock the power of synergy to revolutionize this game-changer!",
        req,
        sigs,
    )
    assert hype.originality < clean.originality


def test_reconcile_brief_deduplicates_and_normalizes_www() -> None:
    sigs = _sample_signals()
    brief = CampaignBrief(
        executive_summary="Summary",
        positioning_statement="Positioning",
        cited_urls=[
            "https://www.auxx.ai/",
            "https://auxx.ai",
            "https://hallucinated.example.com/nope",
        ],
        image_prompt="Hero visual",
    )
    out = _reconcile_brief_cited_urls(brief, sigs)
    assert out.cited_urls == ["https://auxx.ai"]
    assert out.related_urls == []


def test_cost_summary_ignores_errored_and_skipped_calls() -> None:
    tels = [
        SubnetTelemetry(
            step_name="A",
            subnet_name="SN4",
            netuid=4,
            model_or_endpoint="m1",
            latency_ms=100.0,
            status="live",
            routing_path="primary",
            cost_usd=0.001,
            cost_status="actual",
        ),
        SubnetTelemetry(
            step_name="B",
            subnet_name="SN64",
            netuid=64,
            model_or_endpoint="m2",
            latency_ms=50.0,
            status="live",
            routing_path="fallback",
            cost_usd=0.0005,
            cost_status="estimated",
        ),
        SubnetTelemetry(
            step_name="C",
            subnet_name="SN118",
            netuid=118,
            model_or_endpoint="m3",
            latency_ms=80.0,
            status="live",
            routing_path="arena",
            cost_usd=None,
            cost_status="unknown",
        ),
        SubnetTelemetry(
            step_name="D",
            subnet_name="SN22",
            netuid=22,
            model_or_endpoint="m4",
            latency_ms=10.0,
            status="error",
            routing_path="primary",
            cost_usd=99.0,
            cost_status="actual",
        ),
        SubnetTelemetry(
            step_name="E",
            subnet_name="SN19",
            netuid=19,
            model_or_endpoint="m5",
            latency_ms=0.0,
            status="skipped",
            routing_path="fallback",
            cost_usd=50.0,
            cost_status="actual",
        ),
    ]
    summary: CostSummary = _build_cost_summary(tels)
    assert summary.actual_calls == 1
    assert summary.actual_usd == pytest.approx(0.001)
    assert summary.estimated_calls == 1
    assert summary.estimated_usd == pytest.approx(0.0005)
    assert summary.unknown_calls == 1


def test_router_live_arena_requires_two_distinct_configured_keys() -> None:
    assert MultiSubnetRouter({}).can_run_live_arena() is False
    assert MultiSubnetRouter({"SYBIL_API_KEY": "k1"}).can_run_live_arena() is False
    assert MultiSubnetRouter({"SYBIL_API_KEY": "k1", "HEYDITTO_API_KEY": "k2"}).can_run_live_arena() is True


def test_demo_pipeline_runs_deterministically_with_exports() -> None:
    res = run_submesh_pipeline(_sample_req("demo"), runtime_keys={})
    assert res.evidence_status == "simulated"
    assert res.brief is not None
    assert res.arena is not None
    md_doc = render_markdown_report(res)
    html_doc = render_html_report(res)
    pdf_bytes = render_pdf_report(res)
    assert "PulseDesk AI" in md_doc
    assert "PulseDesk AI" in html_doc
    assert pdf_bytes.startswith(b"%PDF-")


def test_html_report_escapes_script_injection_in_brief() -> None:
    res = run_submesh_pipeline(_sample_req("demo"), runtime_keys={})
    assert res.brief is not None
    res.brief.executive_summary = "<script>alert('xss')</script>Safe text"
    html_doc = render_html_report(res)
    assert "<script>alert('xss')</script>" not in html_doc
    assert "&lt;script&gt;alert(&#x27;xss&#x27;)&lt;/script&gt;" in html_doc


@pytest.mark.parametrize(
    "tone,expected_cls",
    [
        ("live", "sm-pill-cyan"),
        ("cyan", "sm-pill-cyan"),
        ("violet", "sm-pill-violet"),
        ("fallback_live", "sm-pill-amber"),
        ("simulated", "sm-pill-slate"),
        ("error", "sm-pill-rose"),
    ],
)
def test_status_pill_css_classes_and_html_escape(tone: str, expected_cls: str) -> None:
    badge = status_pill(tone, "<img src=x>")
    assert expected_cls in badge
    assert "&lt;img src=x&gt;" in badge


def test_benchmark_runs_ledger_is_honest_and_complete() -> None:
    import json

    bench_path = ROOT_DIR / "data" / "benchmark_runs.json"
    data = json.loads(bench_path.read_text(encoding="utf-8"))
    assert data["total_runs"] == 6
    runs = data["runs"]
    assert len(runs) == 6
    assert all(r["evidence_status"] == "verified_live" and r["signals_count"] == 6 for r in runs)
    assert any(r["errors"] for r in runs)  # Honest error reporting preserved
    assert any(r["sn4_score"] is not None and r["sn118_score"] is not None for r in runs)


def test_arena_near_tie_boundary_at_exactly_1_5_points() -> None:
    tie_label = _resolve_arena_winner_label(4, "Sybil Hub", 86.3, 118, "HeyDitto", 87.8)
    assert tie_label.startswith("Near-Tie")
    assert "within 1.5 pts" in tie_label

    decisive_label = _resolve_arena_winner_label(4, "Sybil Hub", 86.2, 118, "HeyDitto", 87.8)
    assert decisive_label == "SN118 (HeyDitto)"


def test_single_llm_baseline_ledger_is_valid() -> None:
    import json

    baseline_path = ROOT_DIR / "data" / "single_llm_baseline.json"
    data = json.loads(baseline_path.read_text(encoding="utf-8"))
    scenarios = data["scenarios"]
    assert len(scenarios) == 3
    assert all(s["submesh_verified_sources"] == 6 and s["submesh_cited_urls"] == 6 for s in scenarios)
    assert sum(s["single_llm_failed_count"] for s in scenarios) >= 1


def test_sn64_catalog_discovery_integrates_into_live_workflow(monkeypatch: pytest.MonkeyPatch) -> None:
    import subnets.gamma_discovery as gd

    gd.clear_chutes_catalog_cache()
    monkeypatch.setattr(
        "pipeline.workflow.fetch_chutes_live_models",
        lambda **kwargs: (
            [{"Model ID": "Qwen/Qwen3.8-27B-TEE", "Pricing (USD)": "$0.10/$0.30 per 1M"}],
            "Fetched 25 live Subnet 64 models (no API key required).",
            42.0,
        ),
    )
    monkeypatch.setattr(
        "pipeline.workflow.fetch_public_web_signals",
        lambda *args, **kwargs: (_sample_signals(), 12.0, "2 verified sources"),
    )
    res = run_submesh_pipeline(
        CampaignRequest(
            business_name="PulseDesk AI",
            prompt="Support triage",
            target_audience="SaaS leads",
            execution_mode="live",
            skip_web_search=True,
            allow_public_web_fallback=True,
            enable_arena=False,
            enable_visuals=False,
            verify_chain_anchor=False,
        ),
        runtime_keys={"SYBIL_API_KEY": ""},
    )
    assert "Qwen/Qwen3.8-27B-TEE" in res.sn64_catalog_summary
    assert any(t.netuid == 64 and t.status == "live" for t in res.telemetry)
    assert "SN64 Model Catalog" in render_markdown_report(res)
