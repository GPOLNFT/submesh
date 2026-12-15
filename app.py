"""SubMesh — Decentralized Market Intelligence & Decision Engine (SaaS Command Center)."""

from __future__ import annotations

import base64
import html
import pandas as pd
import streamlit as st

from config import INFERENCE_SUBNET_KEYS, SUBNET_REGISTRY, get_api_key
from pipeline.report import render_html_report, render_markdown_report, render_pdf_report
from pipeline.schemas import CampaignRequest, SubMeshRunResult
from pipeline.workflow import run_submesh_pipeline
from subnets.gamma_discovery import (
    discover_via_bittensor_sdk,
    fetch_chutes_live_models,
    fetch_finney_chain_status,
    fetch_gamma_services_via_taostats,
)
from subnets.health import SubnetHealthStatus, check_all_subnets_health
from ui.components import (
    render_animated_network_map,
    render_arena_visual_comparison,
    render_evidence_cards,
    render_sidebar_brand,
    render_telemetry_table,
    render_top_header,
    status_pill,
)
from ui.theme import inject_theme

st.set_page_config(
    page_title="SubMesh — Decentralized Intelligence Engine",
    page_icon="🕸️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _runtime_keys() -> dict[str, str]:
    """Read session-scoped API key overrides stored in Streamlit session_state."""
    return dict(st.session_state.get("runtime_keys", {}))


def _render_studio_view(runtime_keys: dict[str, str]) -> None:
    """Primary Evidence-to-Action studio view."""
    any_live_key = any(bool(get_api_key(s.env_key, runtime_keys)) for s in SUBNET_REGISTRY.values())
    default_mode_idx = 0 if any_live_key else 1

    with st.form("submesh_studio_form"):
        c_top1, c_top2, c_top3, c_top4 = st.columns([1.2, 1.4, 1, 1])
        exec_mode = c_top1.radio(
            "Execution Mode",
            options=["live", "demo"],
            index=default_mode_idx,
            format_func=lambda m: "Live Bittensor" if m == "live" else "Demo Simulation",
            horizontal=True,
        )
        primary_subnet = c_top2.selectbox(
            "Primary Inference Subnet",
            options=list(INFERENCE_SUBNET_KEYS),
            index=0 if get_api_key("SYBIL_API_KEY", runtime_keys) or not get_api_key("CHUTES_API_KEY", runtime_keys) else 1,
            format_func=lambda k: f"SN{SUBNET_REGISTRY[k].netuid} · {SUBNET_REGISTRY[k].name}",
        )
        enable_arena = c_top3.checkbox("Subnet Arena (Multi-Subnet)", value=True)
        enable_visuals = c_top4.checkbox("Hero Visual (Corcel SN18)", value=False)

        c1, c2, c3 = st.columns([1, 1.2, 1])
        business_name = c1.text_input("Product / Brand", value="KavaFlow")
        target_audience = c2.text_input("Target Audience", value="Remote software engineers & indie founders")
        budget_note = c3.text_input("Stage / Budget", value="Seed launch · $2,500/mo")

        prompt = st.text_area(
            "Business Challenge & Decision Prompt",
            value=(
                "We are launching a specialty coffee & productivity desk subscription for remote builders. "
                "Identify real competitor gaps from live web/social discussions, propose positioning, and build a 7-day plan."
            ),
            height=90,
        )
        timeout_seconds = st.slider("Per-Subnet Timeout (seconds)", min_value=10, max_value=90, value=35)
        st.markdown(
            '<div class="allow-guard-box">'
            '<div class="allow-guard-title">Evidence Guard Override (Optional)</div>'
            '<div style="font-size:0.8rem;color:#CBD5E1;margin-bottom:4px;">'
            "If SN22 live search fails (e.g. balance required), synthesis halts by default. Check below only to run ungrounded inference on SN4/SN118/SN64:"
            "</div></div>",
            unsafe_allow_html=True,
        )
        allow_evidence_free = st.checkbox(
            "Allow Evidence-Free Analysis if SN22 fails (marks output as UNGROUNDED)",
            value=False,
        )
        submitted = st.form_submit_button("Generate Intelligence Report ->", type="primary", use_container_width=True)

    if submitted:
        if len(business_name.strip()) < 2 or len(prompt.strip()) < 10:
            st.error("Please enter a valid product name (2+ chars) and business challenge (10+ chars).")
            return

        req = CampaignRequest(
            business_name=business_name.strip(),
            prompt=prompt.strip(),
            target_audience=target_audience.strip() or "Early adopters",
            budget_note=budget_note.strip() or "Lean launch",
            execution_mode=exec_mode,  # type: ignore[arg-type]
            allow_evidence_free=allow_evidence_free,
            primary_llm_subnet=primary_subnet,
            enable_arena=enable_arena,
            enable_visuals=enable_visuals,
            timeout_seconds=float(timeout_seconds),
        )
        status_box = st.status("Orchestrating Bittensor Subnets...", expanded=True)
        result = run_submesh_pipeline(req, runtime_keys=runtime_keys, progress_cb=status_box.write)
        st.session_state["last_result"] = result
        status_state = "error" if (result.errors and not result.brief) else "complete"
        status_box.update(
            label=f"Finished in {result.total_latency_ms:.0f} ms · Live Subnets: {len(result.distinct_live_netuids)}",
            state=status_state,
        )
        st.rerun()

    result: SubMeshRunResult | None = st.session_state.get("last_result")
    if not result:
        st.info("Choose Live Bittensor (with configured keys) or Demo Simulation, then click Generate Intelligence Report.")
        return

    render_animated_network_map(result)

    if result.errors:
        st.error("Live execution reported errors (never masked with fake data):\n- " + "\n- ".join(result.errors))

    if result.evidence_status == "unavailable" and result.brief:
        st.warning("UNGROUNDED BRIEF: Live SN22 evidence failed; generated only because Evidence-Free Analysis was explicitly enabled.")

    if result.brief:
        b = result.brief
        st.markdown(
            f'<div class="sm-panel">'
            f'<div class="kpi-label">Executive Decision Brief</div>'
            f'<p style="color:#F1F5F9;margin:8px 0 12px 0;line-height:1.6;">{html.escape(b.executive_summary)}</p>'
            f'<div style="border-left:3px solid #25D9CE;padding:8px 14px;background:rgba(37,217,206,0.06);border-radius:6px;">'
            f'<strong>Positioning:</strong> {html.escape(b.positioning_statement)}</div></div>',
            unsafe_allow_html=True,
        )

        col_l, col_r = st.columns(2)
        with col_l:
            st.markdown("#### Market Opportunities")
            for item in b.market_opportunities:
                st.markdown(f"- {item}")
            st.markdown("#### Social Launch Posts")
            for idx, post in enumerate(b.social_posts, start=1):
                st.markdown(f"{idx}. {post}")
        with col_r:
            st.markdown("#### Competitor Gaps")
            for item in b.competitor_gaps:
                st.markdown(f"- {item}")
            st.markdown("#### Ad Angles")
            for angle in b.ad_angles:
                st.markdown(f"- {angle}")

        st.markdown("#### 7-Day Action Plan")
        for step in b.seven_day_plan:
            st.markdown(f"- {step}")

    if result.visual:
        st.markdown("### Hero Visual Asset (Corcel SN18)")
        if result.visual.image_url:
            st.image(result.visual.image_url, caption=result.visual.note, width=512)
        elif result.visual.image_b64:
            st.image(base64.b64decode(result.visual.image_b64), caption=result.visual.note, width=512)
        elif result.visual.svg_preview:
            st.markdown(result.visual.svg_preview, unsafe_allow_html=True)
            st.caption(result.visual.note)
        else:
            st.caption(f"{result.visual.note} | Prompt: `{result.visual.prompt}`")


def _render_arena_view(result: SubMeshRunResult | None) -> None:
    if not result or not result.arena:
        st.info("Enable Subnet Arena in Intelligence Studio and run a workflow to inspect SN64 vs SN19 scoring.")
        return
    st.caption(
        "Rule-based heuristic comparison across 5 weighted criteria (Evidence 30 · Problem 25 · Action 20 · Audience 15 · Originality 10). "
        "Scores assist decision comparison and do not guarantee real-world outcomes."
    )
    render_arena_visual_comparison(result.arena)


def _render_evidence_view(result: SubMeshRunResult | None) -> None:
    if not result:
        st.info("Run a workflow in Intelligence Studio to populate the SN22 Evidence Library.")
        return
    render_evidence_cards(result.signals)


def _render_ledger_view(result: SubMeshRunResult | None) -> None:
    if not result:
        st.info("Run a workflow in Intelligence Studio to inspect the Execution Telemetry Ledger.")
        return
    st.subheader("Latency Pulse")
    tel_df = pd.DataFrame([{"Subnet": f"SN{t.netuid}", "Latency (ms)": t.latency_ms} for t in result.telemetry])
    st.bar_chart(tel_df, x="Subnet", y="Latency (ms)", color="#25D9CE", use_container_width=True)
    st.subheader("Execution Telemetry Ledger")
    render_telemetry_table(result)


def _render_network_view(runtime_keys: dict[str, str], health_map: dict[str, SubnetHealthStatus]) -> None:
    st.subheader("Endpoint Reachability & Auth Ping")
    st.caption("Performs lightweight HTTP auth/catalog pings (`GET /models` or `POST /search`). Note: HTTP 200 proves reachability, not full inference completion.")
    if st.button("Run Reachability Ping Now", type="primary"):
        with st.spinner("Pinging Bittensor subnet endpoints..."):
            statuses = check_all_subnets_health(runtime_keys)
        st.session_state["health_map"] = {s.key: s for s in statuses}
        st.rerun()

    if health_map:
        rows_html = []
        for h in health_map.values():
            net_lbl = f"SN{h.netuid}" if h.netuid else "API"
            rows_html.append(
                f"<tr><td><strong>{net_lbl}</strong> · {html.escape(h.name)}</td>"
                f"<td>{status_pill(h.status)}</td>"
                f'<td class="mono">{html.escape(h.check_type)}</td>'
                f'<td class="mono">{h.latency_ms:.1f} ms</td>'
                f'<td class="mono">{h.http_status or "—"}</td>'
                f'<td class="mono">{html.escape(h.checked_at)}</td>'
                f"<td>{html.escape(h.detail)}</td></tr>"
            )
        st.markdown(
            '<div class="sm-table-wrap"><table class="sm-table">'
            "<thead><tr><th>Service</th><th>Reachability</th><th>Check Type</th><th>Latency</th><th>HTTP</th><th>Checked At</th><th>Detail</th></tr></thead>"
            f'<tbody>{"".join(rows_html)}</tbody></table></div>',
            unsafe_allow_html=True,
        )

    st.markdown("---")
    st.subheader("Free Keyless Bittensor Mainnet & SN64 Telemetry")
    st.caption("Works immediately with zero API keys: queries public Finney JSON-RPC and live Subnet 64 model registry.")
    if st.button("Fetch Live Finney Block & SN64 Models (Free)", use_container_width=True):
        with st.spinner("Querying Bittensor Finney mainnet & SN64 Chutes..."):
            fin_info, fin_msg, fin_ms = fetch_finney_chain_status()
            ch_rows, ch_msg, ch_ms = fetch_chutes_live_models()
        st.session_state["finney_info"] = fin_info
        st.session_state["finney_msg"] = f"{fin_msg} ({fin_ms:.0f} ms)"
        st.session_state["chutes_catalog"] = ch_rows
        st.session_state["chutes_msg"] = f"{ch_msg} ({ch_ms:.0f} ms)"

    if st.session_state.get("finney_msg"):
        st.success(st.session_state["finney_msg"])
        fin_info = st.session_state.get("finney_info") or {}
        if fin_info:
            f1, f2, f3 = st.columns(3)
            f1.metric("Chain", str(fin_info.get("chain", "Bittensor")))
            f2.metric("Live Finney Block", f"#{fin_info.get('block_number', 0):,}")
            f3.metric("RPC Peers", str(fin_info.get("peers", "n/a")))

    if st.session_state.get("chutes_msg"):
        st.info(st.session_state["chutes_msg"])
        if st.session_state.get("chutes_catalog"):
            st.dataframe(pd.DataFrame(st.session_state["chutes_catalog"]), use_container_width=True, hide_index=True)

    st.markdown("---")
    st.subheader("On-Chain Gamma & Runtime V498 Discovery")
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


def _render_settings_view(runtime_keys: dict[str, str]) -> None:
    st.subheader("Session API Keys & Provider Links")
    st.caption("Keys entered here remain strictly in session memory for testing. For persistent local use, add them to `.env`.")

    with st.form("settings_keys_form"):
        updated: dict[str, str] = {}
        for spec in SUBNET_REGISTRY.values():
            env_set = bool(get_api_key(spec.env_key))
            label = f"SN{spec.netuid} · {spec.name} ({spec.env_key}) — {'Set in .env' if env_set else 'Not in .env'}"
            val = st.text_input(label, value=runtime_keys.get(spec.env_key, ""), type="password")
            if val.strip():
                updated[spec.env_key] = val.strip()

        tao_env = bool(get_api_key("TAOSTATS_API_KEY"))
        tao_val = st.text_input(
            f"Taostats Gamma API (TAOSTATS_API_KEY) — {'Set in .env' if tao_env else 'Optional free key'}",
            value=runtime_keys.get("TAOSTATS_API_KEY", ""),
            type="password",
        )
        if tao_val.strip():
            updated["TAOSTATS_API_KEY"] = tao_val.strip()

        if st.form_submit_button("Save Session Keys", type="primary"):
            st.session_state["runtime_keys"] = updated
            st.success("Session keys updated. Go to Network & Health to verify live connectivity.")


def _render_export_bar(result: SubMeshRunResult | None) -> None:
    """Always-visible top colored export action bar when a run result exists."""
    if not result:
        return
    base_name = result.request.business_name.lower().replace(" ", "_")
    d1, d2, d3 = st.columns(3)
    d1.download_button(
        "⬇ Download PDF Brief",
        data=render_pdf_report(result),
        file_name=f"{base_name}_submesh_brief.pdf",
        mime="application/pdf",
        use_container_width=True,
        key="top_dl_pdf",
    )
    d2.download_button(
        "⬇ Download HTML Brief",
        data=render_html_report(result),
        file_name=f"{base_name}_submesh_brief.html",
        mime="text/html",
        use_container_width=True,
        key="top_dl_html",
    )
    d3.download_button(
        "⬇ Download Markdown Brief",
        data=render_markdown_report(result),
        file_name=f"{base_name}_submesh_brief.md",
        mime="text/markdown",
        use_container_width=True,
        key="top_dl_md",
    )
    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)


def _render_how_to_use_view() -> None:
    """Interactive step-by-step usage guide for users and hackathon judges."""
    st.markdown(
        '<div class="sm-grid-2">'
        '<div class="guide-card"><span class="guide-step">STEP 01 · MODE &amp; KEYS</span>'
        '<h4 style="margin:4px 0 8px 0;">Choose Live or Demo Mode</h4>'
        '<p style="color:#CBD5E1;font-size:0.86rem;line-height:1.6;">'
        'In <strong>Settings &amp; Keys</strong> (or <code>.env</code>), add your Bittensor subnet keys. '
        '<strong>SN4 (Sybil)</strong> and <strong>SN118 (HeyDitto)</strong> work live on free starter tiers. '
        'You can also select <strong>Demo Simulation</strong> to preview the entire pipeline offline.</p></div>'
        '<div class="guide-card"><span class="guide-step">STEP 02 · EVIDENCE GUARD</span>'
        '<h4 style="margin:4px 0 8px 0;">Run Intelligence Studio</h4>'
        '<p style="color:#CBD5E1;font-size:0.86rem;line-height:1.6;">'
        'Describe your product and business challenge. <strong>SN22 (DeSearch)</strong> queries live Web/X/Reddit signals. '
        'If SN22 fails in Live mode, synthesis halts automatically unless you explicitly tick '
        '<strong>Allow Evidence-Free Analysis</strong>.</p></div>'
        '<div class="guide-card"><span class="guide-step">STEP 03 · SUBNET ARENA</span>'
        '<h4 style="margin:4px 0 8px 0;">Compare Subnets &amp; Radar</h4>'
        '<p style="color:#CBD5E1;font-size:0.86rem;line-height:1.6;">'
        'With <strong>Subnet Arena</strong> enabled, two distinct subnets (e.g. SN4 vs SN118) execute in parallel. '
        'Inspect the <strong>5-axis Radar Chart</strong> and transparent heuristic breakdown in <strong>Subnet Arena</strong>.</p></div>'
        '<div class="guide-card"><span class="guide-step">STEP 04 · AUDIT &amp; EXPORT</span>'
        '<h4 style="margin:4px 0 8px 0;">Verify Ledger &amp; Download</h4>'
        '<p style="color:#CBD5E1;font-size:0.86rem;line-height:1.6;">'
        'Check per-call <code>netuid</code>, latency, and 3-way cost accounting (<em>Actual / Estimated / Unknown</em>) in '
        '<strong>Execution Ledger</strong>, or verify live endpoints in <strong>Network &amp; Health</strong>. '
        'Download the finished brief anytime using the colored <strong>⬇ PDF / HTML / Markdown</strong> bar at the top.</p></div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
    st.markdown(
        '<div class="sm-panel">'
        '<div class="kpi-label" style="margin-bottom:8px;">Telemetry Status Badges</div>'
        f'{status_pill("live")} &nbsp; Real API call succeeded &nbsp;&nbsp; '
        f'{status_pill("fallback_live")} &nbsp; Primary failed, secondary subnet took over &nbsp;&nbsp; '
        f'{status_pill("simulated")} &nbsp; Offline Demo Mode &nbsp;&nbsp; '
        f'{status_pill("error")} &nbsp; Real API call failed (never masked)'
        '</div>',
        unsafe_allow_html=True,
    )


def main() -> None:
    """Application entrypoint."""
    inject_theme()
    runtime_keys = _runtime_keys()
    health_map: dict[str, SubnetHealthStatus] = st.session_state.get("health_map", {})
    result: SubMeshRunResult | None = st.session_state.get("last_result")

    any_live = any(bool(get_api_key(s.env_key, runtime_keys)) for s in SUBNET_REGISTRY.values())
    mode_lbl = "LIVE READY" if any_live else "DEMO PREVIEW"
    page = render_sidebar_brand(mode_lbl, runtime_keys, health_map)

    page_meta = {
        "Intelligence Studio": (
            "Decentralized Intelligence Studio",
            "Research live Web/X/Reddit evidence (SN22), route across independent subnets (SN4 <-> SN118 <-> SN64), and export verified briefs.",
        ),
        "Subnet Arena": (
            "Subnet Arena & Decision Scoring",
            "Benchmark two independent Bittensor subnets side-by-side using transparent, rule-based evidence and actionability criteria.",
        ),
        "Evidence Library": (
            "Live Evidence Library (SN22)",
            "Inspect normalized Web, X, and Reddit sources with publication dates and verifiable URLs.",
        ),
        "Execution Ledger": (
            "Execution Telemetry & Cost Ledger",
            "Audit every subnet call, routing path (primary vs failover), latency pulse, token count, and cost.",
        ),
        "Network & Health": (
            "Subnet Network & On-Chain Discovery",
            "Verify real HTTP connectivity per subnet and inspect Gamma / Runtime V498 published services.",
        ),
        "Settings & Keys": (
            "API Keys & Configuration",
            "Manage session-scoped Bittensor subnet API keys securely.",
        ),
        "How to Use": (
            "How to Use SubMesh",
            "Step-by-step guide to running Live Multi-Subnet workflows, Subnet Arena comparisons, and exporting briefs.",
        ),
    }
    title, sub = page_meta[page]
    render_top_header(title, sub, result)
    _render_export_bar(result)

    if page == "Intelligence Studio":
        _render_studio_view(runtime_keys)
    elif page == "Subnet Arena":
        _render_arena_view(result)
    elif page == "Evidence Library":
        _render_evidence_view(result)
    elif page == "Execution Ledger":
        _render_ledger_view(result)
    elif page == "Network & Health":
        _render_network_view(runtime_keys, health_map)
    elif page == "Settings & Keys":
        _render_settings_view(runtime_keys)
    elif page == "How to Use":
        _render_how_to_use_view()


if __name__ == "__main__":
    main()
