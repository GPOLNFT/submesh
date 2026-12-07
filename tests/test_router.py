"""Unit tests for SubMesh cross-subnet routing, workflow, and report exporters."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import SubnetSpec
from pipeline.report import render_html_report, render_markdown_report
from pipeline.schemas import CampaignRequest
from pipeline.workflow import run_submesh_pipeline
from subnets.openai_subnet import SubnetCallError
from subnets.router import MultiSubnetRouter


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
            "image_prompt": "Minimalist neural mesh hero",
        }
    )


def test_automatic_failover_routes_from_sn64_to_sn19() -> None:
    calls: list[int] = []

    def fake_caller(
        spec: SubnetSpec,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        timeout_seconds: float,
    ) -> tuple[str, float, str]:
        calls.append(spec.netuid)
        if spec.netuid == 64:
            raise SubnetCallError("Simulated SN64 timeout")
        return _valid_brief_json("SN19"), 118.4, spec.default_model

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
    )

    assert calls == [64, 19]
    assert "SN19" in output
    assert len(telemetry) == 2
    assert telemetry[0].netuid == 64 and telemetry[0].status == "error"
    assert telemetry[1].netuid == 19 and telemetry[1].status == "fallback_live"
    assert telemetry[1].routing_path == "fallback"


def test_subnet_arena_runs_both_subnets_in_parallel() -> None:
    def fake_caller(
        spec: SubnetSpec,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        timeout_seconds: float,
    ) -> tuple[str, float, str]:
        return f"Hook from SN{spec.netuid}", 95.0 + spec.netuid, spec.default_model

    router = MultiSubnetRouter(
        runtime_keys={"CHUTES_API_KEY": "test-chutes", "NINETEEN_API_KEY": "test-nineteen"},
        caller=fake_caller,
    )
    arena, telemetry = router.run_arena(
        task_label="Hooks",
        primary_key="chutes",
        system_prompt="sys",
        user_prompt="usr",
        simulated_a="sim a",
        simulated_b="sim b",
    )

    assert arena.primary_netuid == 64
    assert arena.secondary_netuid == 19
    assert "SN64" in arena.primary_output
    assert "SN19" in arena.secondary_output
    assert {t.netuid for t in telemetry} == {64, 19}


def test_pipeline_demo_mode_and_report_escaping() -> None:
    req = CampaignRequest(
        business_name="SubMesh <Test>",
        prompt="Build an evidence-backed multi-subnet AI launch workflow for startups.",
        enable_arena=True,
        enable_visuals=True,
    )
    result = run_submesh_pipeline(req, runtime_keys={})

    assert result.distinct_live_netuids == []
    assert len(result.signals) >= 3
    assert result.arena is not None
    assert result.visual is not None
    assert len(result.telemetry) == 5  # SN22 + 2A + Arena A + Arena B + Visual

    md_doc = render_markdown_report(result)
    html_doc = render_html_report(result)
    assert "SubMesh <Test>" in md_doc
    assert "SubMesh &lt;Test&gt;" in html_doc
    assert "SN22" in html_doc
