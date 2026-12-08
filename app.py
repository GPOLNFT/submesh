"""SubMesh — Decentralized Market Intelligence & Decision Engine (Command Center)."""

from __future__ import annotations

import base64
import html
import pandas as pd
import streamlit as st

from config import SUBNET_REGISTRY, get_api_key
from pipeline.report import render_html_report, render_markdown_report, render_pdf_report
from pipeline.schemas import CampaignRequest, SubMeshRunResult
from pipeline.workflow import run_submesh_pipeline
from subnets.gamma_discovery import (
    discover_via_bittensor_sdk,
    fetch_gamma_services_via_taostats,
)

st.set_page_config(
    page_title="SubMesh — Decentralized Intelligence Engine",
    page_icon="🕸️",
    layout="wide",
)

CUSTOM_CSS = """
<style>
.stApp {
    background: radial-gradient(circle at 12% 8%, rgba(37, 217, 206, 0.09), transparent 32%),
                radial-gradient(circle at 88% 12%, rgba(152, 117, 245, 0.11), transparent 34%),
                #10151F;
}
.submesh-hero {
    background: linear-gradient(135deg, #172434 0%, #121A28 100%);
    border: 1px solid rgba(37, 217, 206, 0.25);
    border-radius: 14px;
    padding: 18px 24px;
    margin-bottom: 16px;
}
.submesh-hero h1 {
    margin: 0;
    font-size: 1.75rem;
    color: #F8FAFC;
    letter-spacing: -0.02em;
}
.submesh-badge {
    display: inline-block;
    font-size: 0.72rem;
    font-weight: 600;
    color: #25D9CE;
    border: 1px solid rgba(37, 217, 206, 0.4);
    background: rgba(37, 217, 206, 0.08);
    border-radius: 999px;
    padding: 2px 10px;
    margin-bottom: 6px;
}
.submesh-hero p {
    margin: 6px 0 0 0;
    color: #94A3B8;
    font-size: 0.94rem;
}
.kpi-card {
    background: #172434;
    border: 1px solid rgba(148, 163, 184, 0.16);
    border-radius: 12px;
    padding: 14px 16px;
}
.kpi-label {
    color: #94A3B8;
    font-size: 0.75rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
}
.kpi-value {
    color: #F8FAFC;
    font-size: 1.45rem;
    font-weight: 700;
    margin-top: 4px;
}
.kpi-sub {
    color: #25D9CE;
    font-size: 0.78rem;
    margin-top: 2px;
}
.routing-card {
    background: #141C2B;
    border: 1px solid rgba(152, 117, 245, 0.28);
    border-radius: 14px;
    padding: 16px 20px;
    margin: 12px 0 18px 0;
}
.health-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 10px;
    margin-bottom: 6px;
    border-radius: 8px;
    background: rgba(23, 36, 52, 0.7);
    border: 1px solid rgba(148, 163, 184, 0.12);
    font-size: 0.83rem;
}
.dot-live { color: #25D9CE; font-weight: 600; }
.dot-demo { color: #94A3B8; font-weight: 500; }
</style>
"""


def _inject_styles() -> None:
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def _collect_runtime_keys() -> dict[str, str]:
    """Render sidebar subnet key inputs and live health indicators."""
    st.sidebar.markdown("### SubMesh Console")
    st.sidebar.caption("Session keys stay in memory only. Never persisted to disk or git.")

    overrides: dict[str, str] = {}
    for spec in SUBNET_REGISTRY.values():
        has_env = bool(get_api_key(spec.env_key))
        badge = "🟢 Key Set" if has_env else "⚪ Empty"
        val = st.sidebar.text_input(
            f"SN{spec.netuid} · {spec.name} ({badge})",
            type="password",
            key=f"key_{spec.env_key}",
            help=f"Env var: {spec.env_key} | Docs: {spec.docs_url}",
        )
        if val.strip():
            overrides[spec.env_key] = val.strip()

    has_tao = bool(get_api_key("TAOSTATS_API_KEY"))
    tao_badge = "🟢 Key Set" if has_tao else "⚪ Optional"
    tao_val = st.sidebar.text_input(
        f"Taostats Gamma API ({tao_badge})",
        type="password",
        key="key_TAOSTATS_API_KEY",
        help="Free API key from https://taostats.io/pro/ for Gamma service discovery.",
    )
    if tao_val.strip():
        overrides["TAOSTATS_API_KEY"] = tao_val.strip()

    st.sidebar.markdown("---")
    st.sidebar.markdown("#### Subnet Network")
    for spec in SUBNET_REGISTRY.values():
        configured = bool(get_api_key(spec.env_key, overrides))
        cls = "dot-live" if configured else "dot-demo"
        label = "● Configured" if configured else "○ No Key"
        st.sidebar.markdown(
            f'<div class="health-row"><span><strong>SN{spec.netuid}</strong> {html.escape(spec.name)}</span>'
            f'<span class="{cls}">{label}</span></div>',
            unsafe_allow_html=True,
        )

    return overrides


def _render_kpi_strip(result: SubMeshRunResult | None) -> None:
    """Render top 4 KPI cards reflecting real execution telemetry and cost."""
    if not result:
        cards = [
            ("Subnet Integrations", "04", "SN22 · SN64 · SN19 · SN18"),
            ("Live Subnets Verified", "—", "Run Live or Demo mode"),
            ("Average / Total Runtime", "—", "Awaiting execution"),
            ("Execution Cost", "$—", "Tracked per run"),
        ]
    else:
        failovers = sum(1 for t in result.telemetry if t.routing_path == "fallback")
        live_cnt = len(result.distinct_live_netuids)
        cards = [
            ("Execution Mode", result.request.execution_mode.upper(), f"{len(result.telemetry)} calls logged"),
            ("Live Subnets Verified", f"{live_cnt} / 4", ", ".join(f"SN{n}" for n in result.distinct_live_netuids) or "0 live subnets"),
            ("Total Runtime", f"{result.total_latency_ms:.0f} ms", f"{failovers} failover(s) triggered"),
            ("Execution Cost", f"${result.total_cost_usd:.4f}", "Recorded API metadata"),
        ]

    cols = st.columns(4)
    for col, (lbl, val, sub) in zip(cols, cards):
        col.markdown(
            f'<div class="kpi-card"><div class="kpi-label">{html.escape(lbl)}</div>'
            f'<div class="kpi-value">{html.escape(val)}</div>'
            f'<div class="kpi-sub">{html.escape(sub)}</div></div>',
            unsafe_allow_html=True,
        )


def _render_routing_map(result: SubMeshRunResult) -> None:
    """Render SVG Multi-Subnet Routing Map reflecting actual primary/fallback/error states."""
    used_fallback = any(t.routing_path == "fallback" for t in result.telemetry)
    primary_netuid = 64 if result.request.primary_llm_subnet == "chutes" else 19
    fallback_netuid = 19 if primary_netuid == 64 else 64
    primary_color = "#EF4444" if used_fallback else "#9875F5"
    fallback_color = "#F59E0B" if used_fallback else "#334155"
    fallback_width = "3.5" if used_fallback else "1.5"
    route_caption = (
        f"● Routing Map — Automatic Failover Executed (SN{primary_netuid} → SN{fallback_netuid})"
        if used_fallback
        else f"● Routing Map — Primary Path ({result.request.execution_mode.upper()} Mode)"
    )

    svg = f"""
    <div class="routing-card">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
        <span style="font-weight:600;color:#E2E8F0;">{html.escape(route_caption)}</span>
        <span style="font-size:0.8rem;color:#94A3B8;">
          <span style="color:#9875F5;">● Primary</span> &nbsp;
          <span style="color:#25D9CE;">● Evidence</span> &nbsp;
          <span style="color:#F59E0B;">● Fallback</span>
        </span>
      </div>
      <svg viewBox="0 0 920 175" width="100%" height="175" xmlns="http://www.w3.org/2000/svg">
        <path d="M 140 88 C 190 88, 195 88, 240 88" stroke="#25D9CE" stroke-width="3" fill="none"/>
        <path d="M 390 88 C 440 88, 445 48, 495 48" stroke="{primary_color}" stroke-width="3.5" fill="none"/>
        <path d="M 390 88 C 440 88, 445 132, 495 132" stroke="{fallback_color}" stroke-width="{fallback_width}" stroke-dasharray="6,4" fill="none"/>
        <path d="M 655 48 C 705 48, 705 88, 750 88" stroke="{primary_color}" stroke-width="3" fill="none"/>
        <path d="M 655 132 C 705 132, 705 88, 750 88" stroke="{fallback_color}" stroke-width="{fallback_width}" fill="none"/>

        <rect x="15" y="56" width="125" height="64" rx="12" fill="#172434" stroke="#25D9CE" stroke-width="1.5"/>
        <text x="77" y="83" fill="#F8FAFC" font-size="13" font-weight="600" text-anchor="middle">Decision Prompt</text>
        <text x="77" y="103" fill="#94A3B8" font-size="11" text-anchor="middle">{html.escape(result.request.business_name[:16])}</text>

        <rect x="240" y="56" width="150" height="64" rx="12" fill="#172434" stroke="#25D9CE" stroke-width="1.5"/>
        <text x="315" y="83" fill="#F8FAFC" font-size="13" font-weight="600" text-anchor="middle">SN22 · DeSearch</text>
        <text x="315" y="103" fill="#25D9CE" font-size="11" text-anchor="middle">Live Web/X/Reddit</text>

        <rect x="495" y="16" width="160" height="62" rx="12" fill="#172434" stroke="{primary_color}" stroke-width="1.8"/>
        <text x="575" y="42" fill="#F8FAFC" font-size="13" font-weight="600" text-anchor="middle">SN{primary_netuid} · Primary</text>
        <text x="575" y="61" fill="#C4B5FD" font-size="11" text-anchor="middle">Strategy Synthesis</text>

        <rect x="495" y="100" width="160" height="62" rx="12" fill="#172434" stroke="{fallback_color}" stroke-width="1.5"/>
        <text x="575" y="126" fill="#F8FAFC" font-size="13" font-weight="600" text-anchor="middle">SN{fallback_netuid} · Standby</text>
        <text x="575" y="145" fill="#FBBF24" font-size="11" text-anchor="middle">Failover / Arena</text>

        <rect x="750" y="56" width="155" height="64" rx="12" fill="#172434" stroke="#25D9CE" stroke-width="1.5"/>
        <text x="827" y="83" fill="#F8FAFC" font-size="13" font-weight="600" text-anchor="middle">SN18 &amp; Report ✓</text>
        <text x="827" y="103" fill="#25D9CE" font-size="11" text-anchor="middle">Visual + PDF/HTML</text>
      </svg>
    </div>
    """
    st.markdown(svg, unsafe_allow_html=True)


def _render_intelligence_studio(runtime_keys: dict[str, str]) -> None:
    """Render the primary Evidence-to-Action input form and output view."""
    any_live_key = any(bool(get_api_key(s.env_key, runtime_keys)) for s in SUBNET_REGISTRY.values())
    default_mode_idx = 0 if any_live_key else 1

    with st.expander("Routing & Execution Settings", expanded=True):
        col_r1, col_r2, col_r3, col_r4, col_r5 = st.columns(5)
        exec_mode = col_r1.radio(
            "Execution Mode",
            options=["live", "demo"],
            index=default_mode_idx,
            format_func=lambda m: "Live Subnets" if m == "live" else "Demo Simulation",
            help="Live mode never substitutes fake data on errors. Demo mode previews offline.",
        )
        primary_subnet = col_r2.selectbox(
            "Primary Inference",
            options=["chutes", "nineteen"],
            format_func=lambda k: f"SN{SUBNET_REGISTRY[k].netuid} · {SUBNET_REGISTRY[k].name}",
        )
        enable_arena = col_r3.checkbox("Subnet Arena (SN64 vs SN19)", value=True)
        enable_visuals = col_r4.checkbox("Hero Visual (Corcel SN18)", value=False)
        timeout_seconds = col_r5.slider("Timeout (s)", min_value=10, max_value=90, value=35)

    with st.form("submesh_campaign_form"):
        c1, c2 = st.columns([1, 1])
        business_name = c1.text_input(
            "Product / Brand Name",
            value="KavaFlow",
            placeholder="e.g., KavaFlow, OrbitPay, RoastLab",
        )
        target_audience = c2.text_input(
            "Target Audience",
            value="Remote software engineers & indie founders (24-38)",
        )
        budget_note = st.text_input(
            "Budget / Launch Stage",
            value="Seed-stage launch · $2,500 monthly growth budget",
        )
        prompt = st.text_area(
            "Business Challenge & Decision Context",
            value=(
                "We are launching a specialty coffee & productivity desk subscription for remote builders. "
                "Identify real competitor gaps from live web/social discussions, propose positioning, and map a 7-day launch plan."
            ),
            height=96,
        )
        submitted = st.form_submit_button("Generate Intelligence Report ->", type="primary", use_container_width=True)

    if submitted:
        if len(business_name.strip()) < 2 or len(prompt.strip()) < 10:
            st.error("Please provide a valid product name (2+ chars) and business challenge (10+ chars).")
            return

        req = CampaignRequest(
            business_name=business_name.strip(),
            prompt=prompt.strip(),
            target_audience=target_audience.strip() or "Early adopters",
            budget_note=budget_note.strip() or "Lean launch",
            execution_mode=exec_mode,  # type: ignore[arg-type]
            primary_llm_subnet=primary_subnet,
            enable_arena=enable_arena,
            enable_visuals=enable_visuals,
            timeout_seconds=float(timeout_seconds),
        )

        status_box = st.status("Orchestrating Bittensor Subnets...", expanded=True)
        result = run_submesh_pipeline(
            req,
            runtime_keys=runtime_keys,
            progress_cb=status_box.write,
        )
        st.session_state["last_result"] = result
        status_state = "error" if (result.errors and not result.brief) else "complete"
        status_box.update(
            label=f"Finished in {result.total_latency_ms:.0f} ms · Live Subnets: {len(result.distinct_live_netuids)}",
            state=status_state,
        )

    result: SubMeshRunResult | None = st.session_state.get("last_result")
    if not result:
        st.info("Select Live Subnets (with API keys) or Demo Simulation, then click Generate Intelligence Report.")
        return

    _render_routing_map(result)
    _render_result_details(result)


def _render_result_details(result: SubMeshRunResult) -> None:
    """Display honest error/status banners, downloads, synthesized strategy, and evidence."""
    if result.errors:
        st.error("Some live subnet steps reported errors (never masked with fake data):\n- " + "\n- ".join(result.errors))

    if result.request.execution_mode == "demo":
        st.warning("Running in **Demo Simulation Mode** (explicitly selected). No live subnet APIs were called.")
    elif result.distinct_live_netuids:
        st.success(
            f"Verified Live Bittensor Subnets: {', '.join(f'SN{n}' for n in result.distinct_live_netuids)}"
        )

    base_name = result.request.business_name.lower().replace(" ", "_")
    d1, d2, d3 = st.columns(3)
    d1.download_button(
        "Download PDF Brief",
        data=render_pdf_report(result),
        file_name=f"{base_name}_submesh_brief.pdf",
        mime="application/pdf",
        use_container_width=True,
    )
    d2.download_button(
        "Download HTML Brief",
        data=render_html_report(result),
        file_name=f"{base_name}_submesh_brief.html",
        mime="text/html",
        use_container_width=True,
    )
    d3.download_button(
        "Download Markdown Brief",
        data=render_markdown_report(result),
        file_name=f"{base_name}_submesh_brief.md",
        mime="text/markdown",
        use_container_width=True,
    )

    if result.brief:
        b = result.brief
        st.markdown("### Executive Summary")
        st.write(b.executive_summary)
        st.info(f"**Positioning:** {b.positioning_statement}")

        col_left, col_right = st.columns(2)
        with col_left:
            st.markdown("#### Market Opportunities")
            for item in b.market_opportunities:
                st.markdown(f"- {item}")

            st.markdown("#### Social Launch Posts")
            for idx, post in enumerate(b.social_posts, start=1):
                st.markdown(f"{idx}. {post}")

        with col_right:
            st.markdown("#### Competitor Gaps")
            for item in b.competitor_gaps:
                st.markdown(f"- {item}")

            st.markdown("#### Ad Angles")
            for angle in b.ad_angles:
                st.markdown(f"- {angle}")

        st.markdown("#### 7-Day Execution Plan")
        for step in b.seven_day_plan:
            st.markdown(f"- {step}")

    if result.visual:
        st.markdown("### Campaign Hero Visual (SN18 · Corcel)")
        if result.visual.image_url:
            st.image(result.visual.image_url, caption=result.visual.note, width=512)
        elif result.visual.image_b64:
            st.image(base64.b64decode(result.visual.image_b64), caption=result.visual.note, width=512)
        else:
            st.caption(f"{result.visual.note} | Prompt: `{result.visual.prompt}`")


def _render_arena_and_scoring() -> None:
    """Render Subnet Arena side-by-side comparison with transparent heuristic scoring."""
    result: SubMeshRunResult | None = st.session_state.get("last_result")
    if not result or not result.arena:
        st.info("Enable Subnet Arena and run a workflow in Intelligence Studio to compare SN64 vs SN19.")
        return

    a = result.arena
    st.subheader(f"Subnet Arena — {a.task_label}")
    st.caption(
        "Transparent rule-based evaluation (Evidence 30% · Problem Solving 25% · Actionability 20% · "
        "Audience Fit 15% · Originality 10%). Heuristic scores guide comparison and do not guarantee market outcomes."
    )
    if a.recommended_winner:
        st.success(f"Recommended Strategy (Highest Heuristic Score): **{a.recommended_winner}**")

    a_col, b_col = st.columns(2)
    for col, title, status, model, lat, output, score in [
        (
            a_col,
            f"SN{a.primary_netuid} · {a.primary_subnet}",
            a.primary_status,
            a.primary_model,
            a.primary_latency_ms,
            a.primary_output,
            a.primary_score,
        ),
        (
            b_col,
            f"SN{a.secondary_netuid} · {a.secondary_subnet}",
            a.secondary_status,
            a.secondary_model,
            a.secondary_latency_ms,
            a.secondary_output,
            a.secondary_score,
        ),
    ]:
        with col:
            with st.container(border=True):
                st.markdown(f"**{title}** (`{status}`)")
                st.caption(f"Model: `{model}` · Latency: **{lat:.1f} ms**")
                if score:
                    st.metric("Quality Score", f"{score.total_score} / 100")
                    st.caption(
                        f"Evidence {score.evidence_support}/30 · Problem {score.problem_solving}/25 · "
                        f"Action {score.actionability}/20 · Audience {score.audience_fit}/15 · "
                        f"Originality {score.originality}/10"
                    )
                    st.caption(score.rationale)
                st.write(output)


def _render_evidence_and_ledger() -> None:
    """Render verifiable SN22 evidence library, latency chart, and Execution Telemetry Ledger."""
    result: SubMeshRunResult | None = st.session_state.get("last_result")
    if not result:
        st.info("Run a workflow in Intelligence Studio to inspect retrieved evidence and telemetry.")
        return

    st.subheader("Evidence Library (Subnet 22 · DeSearch)")
    if not result.signals:
        st.warning("No evidence signals were retrieved in this run.")
    else:
        for sig in result.signals:
            with st.container(border=True):
                st.markdown(f"**[{sig.source.upper()}] {sig.title}**")
                st.write(sig.snippet)
                st.caption(f"Date: {sig.published_at or 'n/a'} · URL: {sig.url or 'none'}")

    st.markdown("---")
    c_chart, c_table = st.columns([1, 2])
    with c_chart:
        st.subheader("Latency Pulse")
        tel_df = pd.DataFrame(
            [{"Subnet": f"SN{t.netuid}", "Latency (ms)": t.latency_ms} for t in result.telemetry]
        )
        st.bar_chart(tel_df, x="Subnet", y="Latency (ms)", color="#25D9CE", use_container_width=True)

    with c_table:
        st.subheader("Execution Telemetry Ledger")
        rows = [t.model_dump() for t in result.telemetry]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def _render_gamma_explorer(runtime_keys: dict[str, str]) -> None:
    """Render On-Chain Gamma & Runtime V498 Service Discovery Explorer."""
    st.subheader("On-Chain Gamma & Runtime V498 Service Discovery")
    st.caption(
        "Inspect live subnets publishing OpenAPI/Gamma services via Taostats API or native `bt.services.discover()`."
    )

    c1, c2 = st.columns(2)
    if c1.button("Query Taostats Gamma Services", use_container_width=True):
        tao_key = get_api_key("TAOSTATS_API_KEY", runtime_keys)
        rows, msg, elapsed = fetch_gamma_services_via_taostats(tao_key)
        st.session_state["gamma_msg"] = f"{msg} ({elapsed:.0f} ms)" if elapsed else msg
        st.session_state["gamma_rows"] = rows

    if c2.button("Run Native bt.services.discover()", use_container_width=True):
        sdk_rows, sdk_msg = discover_via_bittensor_sdk()
        st.session_state["sdk_msg"] = sdk_msg
        st.session_state["sdk_rows"] = sdk_rows

    if "gamma_msg" in st.session_state:
        st.info(st.session_state["gamma_msg"])
        if st.session_state.get("gamma_rows"):
            st.dataframe(pd.DataFrame(st.session_state["gamma_rows"]), use_container_width=True)

    if "sdk_msg" in st.session_state:
        st.info(st.session_state["sdk_msg"])
        if st.session_state.get("sdk_rows"):
            st.dataframe(pd.DataFrame(st.session_state["sdk_rows"]), use_container_width=True)

    st.markdown("#### Configured SubMesh Subnets")
    reg_rows = [
        {
            "Netuid": f"SN{s.netuid}",
            "Subnet": s.name,
            "Role": s.role,
            "Default Model / Endpoint": s.default_model,
            "Status": "Key Set" if get_api_key(s.env_key, runtime_keys) else "No Key",
        }
        for s in SUBNET_REGISTRY.values()
    ]
    st.dataframe(pd.DataFrame(reg_rows), use_container_width=True, hide_index=True)


def main() -> None:
    """Application entrypoint."""
    _inject_styles()
    runtime_keys = _collect_runtime_keys()

    st.markdown(
        '<div class="submesh-hero">'
        '<span class="submesh-badge">SUBMESH · EVIDENCE TO ACTION</span>'
        "<h1>Decentralized Market Intelligence &amp; Decision Engine</h1>"
        "<p>Research live Web/X/Reddit evidence (SN22), benchmark independent subnets (SN64 vs SN19), and export verified briefs.</p>"
        "</div>",
        unsafe_allow_html=True,
    )

    _render_kpi_strip(st.session_state.get("last_result"))
    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

    tab_studio, tab_arena, tab_ledger, tab_explorer = st.tabs(
        [
            "Intelligence Studio",
            "Subnet Arena & Scoring",
            "Evidence & Telemetry Ledger",
            "Network Explorer",
        ]
    )
    with tab_studio:
        _render_intelligence_studio(runtime_keys)
    with tab_arena:
        _render_arena_and_scoring()
    with tab_ledger:
        _render_evidence_and_ledger()
    with tab_explorer:
        _render_gamma_explorer(runtime_keys)


if __name__ == "__main__":
    main()
