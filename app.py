"""SubMesh — Decentralized Multi-Subnet Intelligence & Campaign Studio."""

from __future__ import annotations

import base64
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
    page_title="SubMesh — Bittensor Multi-Subnet Studio",
    page_icon="🕸️",
    layout="wide",
)


def _collect_runtime_keys() -> dict[str, str]:
    """Render sidebar key inputs and return non-empty runtime overrides."""
    st.sidebar.header("Subnet API Keys")
    st.sidebar.caption(
        "Keys entered here stay in session memory only. Leave blank to test in Demo Simulation Mode."
    )

    overrides: dict[str, str] = {}
    for spec in SUBNET_REGISTRY.values():
        has_env = bool(get_api_key(spec.env_key))
        badge = "🟢 .env" if has_env else "⚪ demo"
        val = st.sidebar.text_input(
            f"SN{spec.netuid} · {spec.name} ({badge})",
            type="password",
            key=f"key_{spec.env_key}",
            help=f"Env var: {spec.env_key} | Docs: {spec.docs_url}",
        )
        if val.strip():
            overrides[spec.env_key] = val.strip()

    has_tao = bool(get_api_key("TAOSTATS_API_KEY"))
    tao_badge = "🟢 .env" if has_tao else "⚪ optional"
    tao_val = st.sidebar.text_input(
        f"Taostats Gamma API ({tao_badge})",
        type="password",
        key="key_TAOSTATS_API_KEY",
        help="Free API key from https://taostats.io/pro/ for Gamma service discovery.",
    )
    if tao_val.strip():
        overrides["TAOSTATS_API_KEY"] = tao_val.strip()

    return overrides


def _render_campaign_studio(runtime_keys: dict[str, str]) -> None:
    """Render the primary campaign prompt form and synthesized output view."""
    st.subheader("Launch a Multi-Subnet Campaign Workflow")

    with st.expander("Routing & Execution Settings", expanded=False):
        col_r1, col_r2, col_r3, col_r4 = st.columns(4)
        primary_subnet = col_r1.selectbox(
            "Primary Inference Subnet",
            options=["chutes", "nineteen"],
            format_func=lambda k: f"SN{SUBNET_REGISTRY[k].netuid} · {SUBNET_REGISTRY[k].name}",
        )
        enable_arena = col_r2.checkbox("Enable Subnet Arena (SN64 vs SN19)", value=True)
        enable_visuals = col_r3.checkbox("Enable Hero Visual (Corcel)", value=True)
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
            height=100,
        )
        submitted = st.form_submit_button("Run Multi-Subnet Workflow", type="primary", use_container_width=True)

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

        def _on_progress(msg: str) -> None:
            status_box.write(msg)

        result = run_submesh_pipeline(req, runtime_keys=runtime_keys, progress_cb=_on_progress)
        st.session_state["last_result"] = result
        status_box.update(
            label=f"Completed in {result.total_latency_ms:.0f} ms · Live Subnets: {len(result.distinct_live_netuids)}",
            state="complete",
        )

    result: SubMeshRunResult | None = st.session_state.get("last_result")
    if not result:
        st.info("Submit the form above to execute the 3-stage Bittensor workflow.")
        return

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
    """Render Subnet Arena side-by-side comparison and full Execution Telemetry Ledger."""
    result: SubMeshRunResult | None = st.session_state.get("last_result")
    if not result:
        st.info("Run a workflow in the Campaign Studio tab to inspect Subnet Arena and Telemetry.")
        return

    failovers = sum(1 for t in result.telemetry if t.routing_path == "fallback")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Runtime", f"{result.total_latency_ms:.0f} ms")
    m2.metric("Distinct Live Netuids", len(result.distinct_live_netuids))
    m3.metric("Subnet Calls Logged", len(result.telemetry))
    m4.metric("Failover Events", failovers)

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
    st.title("SubMesh")
    st.caption(
        "Decentralized Multi-Subnet Intelligence & Campaign Studio · 2026 Bittensor Global Hackathon (Track 3)"
    )

    runtime_keys = _collect_runtime_keys()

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
