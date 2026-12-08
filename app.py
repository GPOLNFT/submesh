"""SubMesh — Decentralized Multi-Subnet Intelligence & Campaign Command Center."""

from __future__ import annotations

import base64
import html
import pandas as pd
import streamlit as st

from config import SUBNET_REGISTRY, get_api_key
from pipeline.report import render_html_report, render_markdown_report
from pipeline.schemas import CampaignRequest, SubMeshRunResult
from pipeline.workflow import run_submesh_pipeline
from subnets.gamma_discovery import (
    discover_via_bittensor_sdk,
    fetch_gamma_services_via_taostats,
)

st.set_page_config(
    page_title="SubMesh — Bittensor Command Center",
    page_icon="🕸️",
    layout="wide",
)

CUSTOM_CSS = """
<style>
.stApp {
    background: radial-gradient(circle at 15% 10%, rgba(139, 92, 246, 0.14), transparent 35%),
                radial-gradient(circle at 85% 15%, rgba(56, 189, 248, 0.10), transparent 35%),
                #0B0F19;
}
.submesh-hero {
    background: linear-gradient(135deg, rgba(22, 30, 52, 0.92), rgba(15, 21, 38, 0.96));
    border: 1px solid rgba(139, 92, 246, 0.28);
    border-radius: 16px;
    padding: 20px 24px;
    margin-bottom: 18px;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
}
.submesh-hero h1 {
    margin: 0;
    font-size: 1.85rem;
    background: linear-gradient(90deg, #F8FAFC, #C4B5FD, #7DD3FC);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.submesh-hero p {
    margin: 6px 0 0 0;
    color: #94A3B8;
    font-size: 0.95rem;
}
.kpi-card {
    background: rgba(18, 24, 41, 0.88);
    border: 1px solid rgba(148, 163, 184, 0.16);
    border-radius: 14px;
    padding: 14px 16px;
    box-shadow: 0 4px 18px rgba(0, 0, 0, 0.22);
}
.kpi-label {
    color: #94A3B8;
    font-size: 0.78rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
}
.kpi-value {
    color: #F8FAFC;
    font-size: 1.5rem;
    font-weight: 700;
    margin-top: 4px;
}
.kpi-sub {
    color: #38BDF8;
    font-size: 0.8rem;
    margin-top: 2px;
}
.routing-card {
    background: rgba(15, 21, 38, 0.92);
    border: 1px solid rgba(139, 92, 246, 0.25);
    border-radius: 16px;
    padding: 16px 20px;
    margin: 12px 0 18px 0;
}
.health-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 10px;
    margin-bottom: 6px;
    border-radius: 10px;
    background: rgba(255, 255, 255, 0.03);
    border: 1px solid rgba(148, 163, 184, 0.1);
    font-size: 0.84rem;
}
.dot-live { color: #34D399; font-weight: 600; }
.dot-demo { color: #94A3B8; font-weight: 500; }
</style>
"""


def _inject_styles() -> None:
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def _collect_runtime_keys() -> dict[str, str]:
    """Render sidebar subnet key inputs and live health status."""
    st.sidebar.markdown("### SubMesh Console")
    st.sidebar.caption("Session keys stay in memory only. Leave blank to preview in Demo Simulation Mode.")

    overrides: dict[str, str] = {}
    for spec in SUBNET_REGISTRY.values():
        has_env = bool(get_api_key(spec.env_key))
        badge = "🟢 Ready" if has_env else "⚪ Demo"
        val = st.sidebar.text_input(
            f"SN{spec.netuid} · {spec.name} ({badge})",
            type="password",
            key=f"key_{spec.env_key}",
            help=f"Env var: {spec.env_key} | Docs: {spec.docs_url}",
        )
        if val.strip():
            overrides[spec.env_key] = val.strip()

    has_tao = bool(get_api_key("TAOSTATS_API_KEY"))
    tao_badge = "🟢 Ready" if has_tao else "⚪ Optional"
    tao_val = st.sidebar.text_input(
        f"Taostats Gamma API ({tao_badge})",
        type="password",
        key="key_TAOSTATS_API_KEY",
        help="Free API key from https://taostats.io/pro/ for on-chain Gamma service discovery.",
    )
    if tao_val.strip():
        overrides["TAOSTATS_API_KEY"] = tao_val.strip()

    st.sidebar.markdown("---")
    st.sidebar.markdown("#### Subnet Health")
    for spec in SUBNET_REGISTRY.values():
        configured = bool(get_api_key(spec.env_key, overrides))
        cls = "dot-live" if configured else "dot-demo"
        label = "● Live Key" if configured else "○ Demo Mode"
        st.sidebar.markdown(
            f'<div class="health-row"><span><strong>SN{spec.netuid}</strong> {html.escape(spec.name)}</span>'
            f'<span class="{cls}">{label}</span></div>',
            unsafe_allow_html=True,
        )

    return overrides


def _render_kpi_strip(result: SubMeshRunResult | None) -> None:
    """Render top 4 glass KPI cards reflecting real execution telemetry."""
    if not result:
        runtime_val, runtime_sub = "Ready", "Awaiting workflow run"
        live_val, live_sub = "0 / 4", "Configure keys or run Demo"
        calls_val, calls_sub = "0", "Telemetry ledger empty"
        route_val, route_sub = "Auto-Failover", "SN64 ↔ SN19 armed"
    else:
        failovers = sum(1 for t in result.telemetry if t.routing_path == "fallback")
        live_cnt = len(result.distinct_live_netuids)
        runtime_val = f"{result.total_latency_ms:.0f} ms"
        runtime_sub = "End-to-end execution"
        live_val = f"{live_cnt} / 4"
        live_sub = ", ".join(f"SN{n}" for n in result.distinct_live_netuids) or "Demo Simulation Mode"
        calls_val = str(len(result.telemetry))
        calls_sub = "Verified telemetry records"
        route_val = f"{failovers} Failovers" if failovers else "Primary Clean"
        route_sub = "Fallback triggered" if failovers else "0 errors on primary path"

    cards = [
        ("Total Runtime", runtime_val, runtime_sub),
        ("Distinct Live Subnets", live_val, live_sub),
        ("Subnet Calls Logged", calls_val, calls_sub),
        ("Routing Health", route_val, route_sub),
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
    """Render a glowing SVG multi-subnet routing map reflecting the actual run path."""
    used_fallback = any(t.routing_path == "fallback" for t in result.telemetry)
    primary_netuid = 64 if result.request.primary_llm_subnet == "chutes" else 19
    fallback_netuid = 19 if primary_netuid == 64 else 64
    primary_color = "#EF4444" if used_fallback else "#8B5CF6"
    fallback_color = "#F59E0B" if used_fallback else "#334155"
    fallback_width = "3.5" if used_fallback else "1.5"
    route_caption = (
        f"● Live Routing Map — Automatic Failover Activated (SN{primary_netuid} → SN{fallback_netuid})"
        if used_fallback
        else f"● Live Routing Map — Primary Path Healthy (SN22 → SN{primary_netuid} → Visual/Export)"
    )

    svg = f"""
    <div class="routing-card">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
        <span style="font-weight:600;color:#E2E8F0;">{html.escape(route_caption)}</span>
        <span style="font-size:0.8rem;color:#94A3B8;">
          <span style="color:#8B5CF6;">● Primary</span> &nbsp;
          <span style="color:#38BDF8;">● Arena</span> &nbsp;
          <span style="color:#F59E0B;">● Fallback</span>
        </span>
      </div>
      <svg viewBox="0 0 920 175" width="100%" height="175" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <linearGradient id="gMain" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stop-color="#38BDF8"/>
            <stop offset="100%" stop-color="#8B5CF6"/>
          </linearGradient>
        </defs>
        <!-- Flow Paths -->
        <path d="M 140 88 C 190 88, 195 88, 240 88" stroke="#38BDF8" stroke-width="3" fill="none"/>
        <path d="M 390 88 C 440 88, 445 48, 495 48" stroke="{primary_color}" stroke-width="3.5" fill="none"/>
        <path d="M 390 88 C 440 88, 445 132, 495 132" stroke="{fallback_color}" stroke-width="{fallback_width}" stroke-dasharray="6,4" fill="none"/>
        <path d="M 655 48 C 705 48, 705 88, 750 88" stroke="{primary_color}" stroke-width="3" fill="none"/>
        <path d="M 655 132 C 705 132, 705 88, 750 88" stroke="{fallback_color}" stroke-width="{fallback_width}" fill="none"/>

        <!-- Node 1: Prompt Intake -->
        <rect x="15" y="56" width="125" height="64" rx="12" fill="#131B2E" stroke="#38BDF8" stroke-width="1.5"/>
        <text x="77" y="83" fill="#F8FAFC" font-size="13" font-weight="600" text-anchor="middle">Prompt Intake</text>
        <text x="77" y="103" fill="#94A3B8" font-size="11" text-anchor="middle">{html.escape(result.request.business_name[:16])}</text>

        <!-- Node 2: SN22 -->
        <rect x="240" y="56" width="150" height="64" rx="12" fill="#131B2E" stroke="#38BDF8" stroke-width="1.5"/>
        <text x="315" y="83" fill="#F8FAFC" font-size="13" font-weight="600" text-anchor="middle">SN22 · DeSearch</text>
        <text x="315" y="103" fill="#38BDF8" font-size="11" text-anchor="middle">Live Web/X/Reddit</text>

        <!-- Node 3A: Primary LLM -->
        <rect x="495" y="16" width="160" height="62" rx="12" fill="#161D35" stroke="{primary_color}" stroke-width="1.8"/>
        <text x="575" y="42" fill="#F8FAFC" font-size="13" font-weight="600" text-anchor="middle">SN{primary_netuid} · Primary</text>
        <text x="575" y="61" fill="#C4B5FD" font-size="11" text-anchor="middle">Strategy Synthesis</text>

        <!-- Node 3B: Secondary / Fallback / Arena -->
        <rect x="495" y="100" width="160" height="62" rx="12" fill="#131B2E" stroke="{fallback_color}" stroke-width="1.5"/>
        <text x="575" y="126" fill="#F8FAFC" font-size="13" font-weight="600" text-anchor="middle">SN{fallback_netuid} · Standby</text>
        <text x="575" y="145" fill="#FBBF24" font-size="11" text-anchor="middle">Failover / Arena</text>

        <!-- Node 4: Visual + Deliver -->
        <rect x="750" y="56" width="155" height="64" rx="12" fill="#131B2E" stroke="#34D399" stroke-width="1.5"/>
        <text x="827" y="83" fill="#F8FAFC" font-size="13" font-weight="600" text-anchor="middle">SN18 &amp; Deliver ✓</text>
        <text x="827" y="103" fill="#34D399" font-size="11" text-anchor="middle">Visual + Brief Export</text>
      </svg>
    </div>
    """
    st.markdown(svg, unsafe_allow_html=True)


def _render_campaign_studio(runtime_keys: dict[str, str]) -> None:
    """Render the primary campaign prompt form and synthesized output view."""
    with st.expander("Routing & Execution Settings", expanded=False):
        col_r1, col_r2, col_r3, col_r4 = st.columns(4)
        primary_subnet = col_r1.selectbox(
            "Primary Inference Subnet",
            options=["chutes", "nineteen"],
            format_func=lambda k: f"SN{SUBNET_REGISTRY[k].netuid} · {SUBNET_REGISTRY[k].name}",
        )
        enable_arena = col_r2.checkbox("Enable Subnet Arena (SN64 vs SN19)", value=True)
        enable_visuals = col_r3.checkbox("Enable Hero Visual (Corcel SN18)", value=True)
        timeout_seconds = col_r4.slider("Timeout per Subnet (s)", min_value=10, max_value=90, value=35)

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
            "Business Goal & Product Context",
            value=(
                "Launch a smart subscription specialty coffee & productivity desk kit for remote builders. "
                "We need live market/competitor angles, positioning, social launch posts, and ad hooks."
            ),
            height=96,
        )
        submitted = st.form_submit_button("Deploy Multi-Subnet Workflow", type="primary", use_container_width=True)

    if submitted:
        if len(business_name.strip()) < 2 or len(prompt.strip()) < 10:
            st.error("Please provide a valid product name (2+ chars) and campaign prompt (10+ chars).")
            return

        req = CampaignRequest(
            business_name=business_name.strip(),
            prompt=prompt.strip(),
            target_audience=target_audience.strip() or "Early adopters",
            budget_note=budget_note.strip() or "Lean launch",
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
        history = st.session_state.setdefault("run_history", [])
        history.append(
            {
                "Run": f"#{len(history) + 1} {req.business_name[:12]}",
                "Total Latency (ms)": result.total_latency_ms,
                "Live Subnets": len(result.distinct_live_netuids),
            }
        )
        status_box.update(
            label=f"Completed in {result.total_latency_ms:.0f} ms · Live Subnets: {len(result.distinct_live_netuids)}",
            state="complete",
        )

    result: SubMeshRunResult | None = st.session_state.get("last_result")
    if not result:
        st.info("Submit the form above to execute the 3-stage Bittensor workflow.")
        return

    _render_routing_map(result)
    _render_result_details(result)


def _render_result_details(result: SubMeshRunResult) -> None:
    """Display synthesized brief, live SN22 signals, visual preview, and downloads."""
    b = result.brief

    if result.distinct_live_netuids:
        st.success(
            f"Live Bittensor Subnets verified in this run: "
            f"{', '.join(f'SN{n}' for n in result.distinct_live_netuids)}"
        )
    else:
        st.warning(
            "Running in **Demo Simulation Mode** (no live subnet API keys configured). "
            "Add keys in the sidebar or `.env` to run against live Bittensor subnets."
        )

    d1, d2 = st.columns(2)
    d1.download_button(
        "Download HTML Brief",
        data=render_html_report(result),
        file_name=f"{result.request.business_name.lower().replace(' ', '_')}_submesh_brief.html",
        mime="text/html",
        use_container_width=True,
    )
    d2.download_button(
        "Download Markdown Brief",
        data=render_markdown_report(result),
        file_name=f"{result.request.business_name.lower().replace(' ', '_')}_submesh_brief.md",
        mime="text/markdown",
        use_container_width=True,
    )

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

    st.markdown("#### 7-Day Launch Plan")
    for step in b.seven_day_plan:
        st.markdown(f"- {step}")

    st.markdown("### Live Market Signals (Subnet 22 · DeSearch)")
    for sig in result.signals:
        with st.container(border=True):
            st.markdown(f"**[{sig.source.upper()}] {sig.title}**")
            st.write(sig.snippet)
            if sig.url:
                st.caption(sig.url)

    if result.visual:
        st.markdown("### Campaign Hero Visual")
        if result.visual.image_url:
            st.image(result.visual.image_url, caption=result.visual.note, width=512)
        elif result.visual.image_b64:
            st.image(base64.b64decode(result.visual.image_b64), caption=result.visual.note, width=512)
        else:
            st.caption(f"{result.visual.note} | Prompt: `{result.visual.prompt}`")


def _render_arena_and_telemetry() -> None:
    """Render Subnet Arena side-by-side comparison, latency pulse, and telemetry ledger."""
    result: SubMeshRunResult | None = st.session_state.get("last_result")
    if not result:
        st.info("Run a workflow in the Campaign Studio tab to inspect Subnet Arena and Telemetry.")
        return

    if result.arena:
        st.subheader(f"Subnet Arena — {result.arena.task_label}")
        a_col, b_col = st.columns(2)
        with a_col:
            with st.container(border=True):
                st.markdown(
                    f"**SN{result.arena.primary_netuid} · {result.arena.primary_subnet}** "
                    f"(`{result.arena.primary_status}`)"
                )
                st.caption(
                    f"Model: `{result.arena.primary_model}` · Latency: **{result.arena.primary_latency_ms:.1f} ms**"
                )
                st.write(result.arena.primary_output)
        with b_col:
            with st.container(border=True):
                st.markdown(
                    f"**SN{result.arena.secondary_netuid} · {result.arena.secondary_subnet}** "
                    f"(`{result.arena.secondary_status}`)"
                )
                st.caption(
                    f"Model: `{result.arena.secondary_model}` · Latency: **{result.arena.secondary_latency_ms:.1f} ms**"
                )
                st.write(result.arena.secondary_output)

    c_chart, c_table = st.columns([1, 2])
    with c_chart:
        st.subheader("Latency Pulse")
        tel_df = pd.DataFrame(
            [{"Subnet": f"SN{t.netuid}", "Latency (ms)": t.latency_ms} for t in result.telemetry]
        )
        st.bar_chart(tel_df, x="Subnet", y="Latency (ms)", color="#8B5CF6", use_container_width=True)

    with c_table:
        st.subheader("Bittensor Execution Telemetry Ledger")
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
            "Status": "Configured" if get_api_key(s.env_key, runtime_keys) else "Demo Mode",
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
        "<h1>SubMesh Command Center</h1>"
        "<p>Orchestrate live Bittensor Subnets, automatic failover routing, parallel Subnet Arena benchmarks, and verifiable telemetry.</p>"
        "</div>",
        unsafe_allow_html=True,
    )

    _render_kpi_strip(st.session_state.get("last_result"))
    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    tab_studio, tab_arena, tab_explorer = st.tabs(
        ["Campaign Studio", "Subnet Arena & Telemetry", "On-Chain Service Explorer"]
    )
    with tab_studio:
        _render_campaign_studio(runtime_keys)
    with tab_arena:
        _render_arena_and_telemetry()
    with tab_explorer:
        _render_gamma_explorer(runtime_keys)


if __name__ == "__main__":
    main()
