"""SubMesh — One Question. Verified Action Plan. (Bittensor Multi-Subnet Workspace)."""

from __future__ import annotations

import base64
import html
import importlib.util
from pathlib import Path
import pandas as pd
import streamlit as st

from config import (
    INFERENCE_SUBNET_KEYS,
    SUBNET_REGISTRY,
    configured_inference_keys,
    get_api_key,
)
from pipeline.report import render_html_report, render_markdown_report, render_pdf_report
from pipeline.schemas import CampaignRequest, SubMeshRunResult
from pipeline.workflow import run_submesh_pipeline
from subnets.gamma_discovery import (
    discover_via_bittensor_sdk,
    fetch_chutes_live_models,
    fetch_finney_chain_status,
    fetch_gamma_services_via_taostats,
)
from subnets.health import (
    SubnetHealthStatus,
    check_all_subnets_health,
    check_subnet_health,
    is_sn22_search_ready,
)
from subnets.openai_subnet import call_openai_compatible_subnet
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
    page_title="SubMesh — AI Decision Workspace",
    page_icon="🕸️",
    layout="wide",
    initial_sidebar_state="expanded",
)

SHOWCASE_PATH = Path(__file__).resolve().parent / "data" / "showcase_run.json"
MAX_PUBLIC_LIVE_RUNS = 6

SCENARIO_PRESETS: dict[str, dict[str, str]] = {
    "KavaFlow (Specialty Coffee Kit)": {
        "business": "KavaFlow",
        "audience": "Remote software engineers & indie founders",
        "budget": "Seed launch · $2,500/mo",
        "prompt": (
            "We are launching a specialty coffee & focus desk subscription for remote builders. "
            "Identify competitor gaps, strong positioning, launch posts, and a clear 7-day action plan."
        ),
    },
    "PulseDesk AI (B2B SaaS Support)": {
        "business": "PulseDesk AI",
        "audience": "SaaS support leads & engineering managers",
        "budget": "Seed launch · $4,000/mo",
        "prompt": (
            "B2B customer support triage assistant for SaaS teams using live ticket routing. "
            "Identify positioning, competitor gaps, launch posts, and a 7-day execution plan."
        ),
    },
}


def _runtime_keys() -> dict[str, str]:
    """Read session-scoped API key overrides stored in Streamlit session_state."""
    return dict(st.session_state.get("runtime_keys", {}))


def _load_showcase_run() -> None:
    """Load the captured live SN4+SN118 JSON fixture for instant inspection."""
    if not SHOWCASE_PATH.exists():
        st.error("Showcase fixture not found.")
        return
    result = SubMeshRunResult.model_validate_json(SHOWCASE_PATH.read_text(encoding="utf-8"))
    st.session_state["last_result"] = result
    st.session_state["last_banner"] = (
        "Loaded live grounded run (PulseDesk AI: 6 fresh URLs, SN4 & SN118 AI, SN19 Chain Anchor). "
        "Inspect Evidence Library, Arena, Ledger, or download the brief."
    )
    st.rerun()


@st.cache_data(ttl=120, show_spinner=False)
def _cached_desearch_probe(desearch_key: str) -> dict[str, object]:
    """Run zero-cost SN22 balance ping at most once per 120s per API key."""
    status = check_subnet_health("desearch", runtime_keys={"DESEARCH_API_KEY": desearch_key})
    return status.model_dump()


def _resolve_sn22_ready(runtime_keys: dict[str, str]) -> bool:
    """Resolve SN22 search readiness automatically on startup without paid search calls."""
    health_map: dict[str, SubnetHealthStatus] = dict(st.session_state.get("health_map", {}))
    ready, status = is_sn22_search_ready(
        health_map,
        runtime_keys,
        probe_fn=lambda rk: SubnetHealthStatus.model_validate(
            _cached_desearch_probe(get_api_key("DESEARCH_API_KEY", rk))
        ),
    )
    if status is not None and "desearch" not in health_map:
        health_map["desearch"] = status
        st.session_state["health_map"] = health_map
    return ready


def _run_quick_sample(runtime_keys: dict[str, str]) -> None:
    """Run a 1-click sample using the best available mode so no page is a dead end."""
    active_inf = configured_inference_keys(runtime_keys)
    has_live_ai = bool(active_inf)
    use_sn22 = _resolve_sn22_ready(runtime_keys)
    req = CampaignRequest(
        business_name="KavaFlow",
        prompt=SCENARIO_PRESETS["KavaFlow (Specialty Coffee Kit)"]["prompt"],
        target_audience="Remote engineers & indie founders",
        budget_note="Seed launch · $2,500/mo",
        execution_mode="live" if has_live_ai else "demo",
        skip_web_search=not use_sn22,
        allow_evidence_free=not use_sn22,
        allow_public_web_fallback=True,
        verify_chain_anchor=True,
        primary_llm_subnet=active_inf[0] if active_inf else "sybil",  # type: ignore[arg-type]
        enable_arena=(len(active_inf) >= 2) or not has_live_ai,
        enable_visuals=bool(get_api_key("HEYDITTO_API_KEY", runtime_keys)) or not has_live_ai,
        timeout_seconds=40.0,
    )
    with st.spinner("Running SubMesh workflow..."):
        result = run_submesh_pipeline(req, runtime_keys=runtime_keys)
    st.session_state["last_result"] = result
    st.session_state["last_banner"] = (
        f"Completed in {result.total_latency_ms / 1000:.1f}s · {len(result.distinct_live_netuids)} Live AI(s)"
    )
    st.rerun()


def _render_studio_view(runtime_keys: dict[str, str]) -> None:
    """Primary human-first Intelligence Studio view."""
    active_inf = configured_inference_keys(runtime_keys)
    has_live_ai = bool(active_inf)
    has_sn22 = bool(get_api_key("DESEARCH_API_KEY", runtime_keys))
    has_visual_live = bool(get_api_key("HEYDITTO_API_KEY", runtime_keys))

    # Quick-fill preset + Showcase fixture row
    p_col1, p_col2, p_col3 = st.columns([1.25, 1.15, 1.35])
    preset_choice = p_col1.selectbox("Sample Scenario", options=list(SCENARIO_PRESETS.keys()), label_visibility="collapsed")
    if p_col2.button("Load Scenario into Form", use_container_width=True):
        st.session_state["preset_active"] = SCENARIO_PRESETS[preset_choice]
        st.rerun()
    if p_col3.button("Load Live Grounded Showcase", use_container_width=True):
        _load_showcase_run()

    active_preset = st.session_state.get("preset_active", SCENARIO_PRESETS["KavaFlow (Specialty Coffee Kit)"])

    _resolve_sn22_ready(runtime_keys)
    mode_options = ["live_full", "live_ai", "demo"]
    mode_labels = {
        "live_full": "Live Grounded Run (Fresh Web Proof + SN4 & SN118 AI + SN19 Chain Anchor)",
        "live_ai": "Live AI & Visuals (SN4 + SN118 Reasoning, No Web Search)",
        "demo": "Offline Demo Preview (No Keys Needed)",
    }
    # Always default to Live Grounded Run when inference keys are configured ($0.00 fallback included)
    default_mode_idx = 0 if has_live_ai else 2

    with st.form("submesh_studio_form"):
        run_profile = st.selectbox(
            "Workflow Mode",
            options=mode_options,
            index=default_mode_idx,
            format_func=lambda m: mode_labels[m],
        )
        c_chk1, c_chk2 = st.columns(2)
        enable_arena = c_chk1.checkbox(
            "Compare 2 AIs Side-by-Side (Arena)",
            value=(len(active_inf) >= 2) or not has_live_ai,
        )
        enable_visuals = c_chk2.checkbox(
            "Generate Hero Visual (SN118)",
            value=has_visual_live or not has_live_ai,
        )

        c1, c2, c3 = st.columns([1, 1.2, 1])
        business_name = c1.text_input("Product / Business Name", value=active_preset["business"])
        target_audience = c2.text_input("Target Customers", value=active_preset["audience"])
        budget_note = c3.text_input("Stage / Budget", value=active_preset["budget"])

        prompt = st.text_area(
            "What decision or launch challenge do you want solved?",
            value=active_preset["prompt"],
            height=92,
        )

        with st.expander("Advanced Routing & Evidence Settings", expanded=False):
            a1, a2 = st.columns(2)
            default_pri = active_inf[0] if active_inf else INFERENCE_SUBNET_KEYS[0]
            primary_subnet = a1.selectbox(
                "Primary Reasoning AI",
                options=list(INFERENCE_SUBNET_KEYS),
                index=list(INFERENCE_SUBNET_KEYS).index(default_pri),
                format_func=lambda k: f"SN{SUBNET_REGISTRY[k].netuid} · {SUBNET_REGISTRY[k].name}",
            )
            timeout_seconds = a2.slider("Max Wait Per AI (seconds)", min_value=15, max_value=90, value=40)
            st.markdown(
                '<div class="allow-guard-box">'
                '<div class="allow-guard-title">Evidence Guard Override (Full Grounded Mode)</div>'
                '<div style="font-size:0.8rem;color:#CBD5E1;margin-bottom:4px;">'
                "If SN22 web search fails, synthesis stops by default. Tick below only to continue without live sources:"
                "</div></div>",
                unsafe_allow_html=True,
            )
            allow_evidence_free = st.checkbox(
                "Allow Evidence-Free Analysis if SN22 fails (marks brief as UNGROUNDED)",
                value=False,
            )

        submitted = st.form_submit_button("Create Verified Action Plan ->", type="primary", use_container_width=True)

    if submitted:
        if len(business_name.strip()) < 2 or len(prompt.strip()) < 10:
            st.error("Please enter a product name (2+ chars) and business challenge (10+ chars).")
            return

        is_demo = run_profile == "demo"
        if not is_demo and not runtime_keys:
            runs_used = int(st.session_state.get("public_live_runs", 0))
            if runs_used >= MAX_PUBLIC_LIVE_RUNS:
                st.warning(
                    f"Session limit ({MAX_PUBLIC_LIVE_RUNS} hosted live runs) reached. "
                    "Add your own keys under Settings & Keys or switch to Offline Demo Preview."
                )
                return
            st.session_state["public_live_runs"] = runs_used + 1

        skip_search = run_profile == "live_ai"
        req = CampaignRequest(
            business_name=business_name.strip(),
            prompt=prompt.strip(),
            target_audience=target_audience.strip() or "Early adopters",
            budget_note=budget_note.strip() or "Lean launch",
            execution_mode="demo" if is_demo else "live",
            skip_web_search=skip_search,
            allow_evidence_free=allow_evidence_free or skip_search,
            allow_public_web_fallback=(run_profile == "live_full"),
            verify_chain_anchor=(not is_demo),
            primary_llm_subnet=primary_subnet,
            enable_arena=enable_arena,
            enable_visuals=enable_visuals,
            timeout_seconds=float(timeout_seconds),
        )
        status_box = st.status("Running Bittensor AI Pipeline...", expanded=True)
        result = run_submesh_pipeline(req, runtime_keys=runtime_keys, progress_cb=status_box.write)
        st.session_state["last_result"] = result
        if result.brief is not None:
            st.session_state["last_banner"] = (
                f"Completed in {result.total_latency_ms / 1000:.1f}s | {len(result.distinct_live_netuids)} Live Bittensor AI(s)"
            )
        else:
            st.session_state["last_banner"] = ""
        st.rerun()

    if st.session_state.get("last_banner"):
        st.success(st.session_state["last_banner"])

    result: SubMeshRunResult | None = st.session_state.get("last_result")
    if not result:
        st.info("Click **Create Verified Action Plan ->** above or **Load Live Grounded Showcase** to explore.")
        return

    render_animated_network_map(result)

    if result.errors:
        st.error("Live execution reported errors:\n- " + "\n- ".join(result.errors))
        if result.brief is None and any("402" in e or "Synthesis halted" in e for e in result.errors):
            if st.button("Continue Now with Live SN4 + SN118 Reasoning (Skip Unfunded SN22) ->", type="primary"):
                fallback_req = result.request.model_copy(update={"skip_web_search": True, "allow_evidence_free": True})
                with st.spinner("Running Live SN4 + SN118 Reasoning..."):
                    recovered = run_submesh_pipeline(fallback_req, runtime_keys=runtime_keys)
                st.session_state["last_result"] = recovered
                st.session_state["last_banner"] = (
                    f"Completed in {recovered.total_latency_ms / 1000:.1f}s | {len(recovered.distinct_live_netuids)} Live Bittensor AI(s)"
                )
                st.rerun()

    if result.evidence_status == "unavailable" and result.brief:
        st.info(
            "Generated via **Live AI Reasoning** without live SN22 web search attached. "
            "Exported PDF, HTML, and Markdown files note this status clearly."
        )

    if result.brief:
        b = result.brief
        st.markdown(
            f'<div class="sm-panel">'
            f'<div class="kpi-label">Executive Action Brief</div>'
            f'<p style="color:#F1F5F9;margin:8px 0 12px 0;line-height:1.6;">{html.escape(b.executive_summary)}</p>'
            f'<div style="border-left:3px solid #2DD4BF;padding:10px 14px;background:rgba(45,212,191,0.07);border-radius:8px;">'
            f'<strong>Core Positioning:</strong> {html.escape(b.positioning_statement)}</div></div>',
            unsafe_allow_html=True,
        )

        col_l, col_r = st.columns(2)
        with col_l:
            if b.target_personas:
                st.markdown("#### Target Personas")
                for p in b.target_personas:
                    st.markdown(f"- {p}")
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

        st.markdown("#### 7-Day Execution Plan")
        for step in b.seven_day_plan:
            st.markdown(f"- {step}")

    if result.visual:
        st.markdown("### Generated Campaign Visual")
        if result.visual.image_url:
            st.image(result.visual.image_url, caption=result.visual.note, width=512)
        elif result.visual.image_b64:
            st.image(base64.b64decode(result.visual.image_b64), caption=result.visual.note, width=512)
        elif result.visual.svg_preview:
            st.markdown(result.visual.svg_preview, unsafe_allow_html=True)
            st.caption(result.visual.note)
        else:
            st.caption(f"{result.visual.note} | Prompt: `{result.visual.prompt}`")


def _render_arena_view(result: SubMeshRunResult | None, runtime_keys: dict[str, str]) -> None:
    if not result or not result.arena:
        active_inf = configured_inference_keys(runtime_keys)
        if result and result.request.execution_mode == "live" and len(active_inf) < 2:
            st.info("Arena requires at least 2 configured inference subnet keys in Live Mode. Add another key in Settings & Keys or load the captured SN4+SN118 showcase.")
        else:
            st.info("No Arena comparison yet. Run a workflow or load a sample below.")
        c1, c2 = st.columns(2)
        if c1.button("Run 1-Click Sample Comparison", type="primary", use_container_width=True):
            _run_quick_sample(runtime_keys)
        if c2.button("Load Live Grounded Showcase", use_container_width=True):
            _load_showcase_run()
        return
    st.caption(
        "Heuristic Rubric Comparison across 5 weighted criteria (Evidence 30 · Problem 25 · Action 20 · Audience 15 · Originality 10). "
        "Scores guide comparison and do not guarantee real-world outcomes."
    )
    render_arena_visual_comparison(result.arena)


def _render_evidence_view(result: SubMeshRunResult | None, runtime_keys: dict[str, str]) -> None:
    if not result:
        st.info("No run yet. Launch a 1-click sample below to inspect source evidence cards.")
        if st.button("Run 1-Click Sample Preview", type="primary"):
            _run_quick_sample(runtime_keys)
        return
    if result.request.skip_web_search and not result.signals:
        st.info("Web search was skipped in **Live AI & Visuals** mode. Switch to **Full Grounded Run** (with funded SN22) or **Offline Demo Preview** to view web/X/Reddit source cards.")
        return
    render_evidence_cards(result.signals)


def _render_ledger_view(result: SubMeshRunResult | None, runtime_keys: dict[str, str]) -> None:
    if not result:
        st.info("No audit records yet. Launch a 1-click sample or load the captured SN4+SN118 run.")
        c1, c2 = st.columns(2)
        if c1.button("Run 1-Click Sample Preview", type="primary", use_container_width=True):
            _run_quick_sample(runtime_keys)
        if c2.button("Load Live Grounded Showcase", use_container_width=True):
            _load_showcase_run()
        return
    st.subheader("Response Speed by Bittensor AI")
    tel_df = pd.DataFrame([{"Subnet": f"SN{t.netuid}", "Latency (ms)": t.latency_ms} for t in result.telemetry])
    st.bar_chart(tel_df, x="Subnet", y="Latency (ms)", color="#2DD4BF", use_container_width=True)
    st.subheader("Full Execution & Cost Audit Trail")
    render_telemetry_table(result)


def _render_network_view(runtime_keys: dict[str, str], health_map: dict[str, SubnetHealthStatus]) -> None:
    st.subheader("1. Parallel Reachability & Balance Check")
    st.caption("Checks endpoints and balances in parallel (uses zero-cost GET /desearch/balance for SN22).")

    b1, b2 = st.columns(2)
    if b1.button("Run Reachability & Balance Ping", type="primary", use_container_width=True):
        with st.spinner("Checking all Bittensor endpoints in parallel..."):
            statuses = check_all_subnets_health(runtime_keys)
        st.session_state["health_map"] = {s.key: s for s in statuses}
        st.rerun()

    if b2.button("Run Live AI Inference Smoke Test (SN4 + SN118)", use_container_width=True):
        smoke_rows = []
        for k in ("sybil", "heyditto"):
            key_val = get_api_key(SUBNET_REGISTRY[k].env_key, runtime_keys)
            if not key_val:
                smoke_rows.append(f"SN{SUBNET_REGISTRY[k].netuid} ({SUBNET_REGISTRY[k].name}): Key not set")
                continue
            try:
                res = call_openai_compatible_subnet(
                    SUBNET_REGISTRY[k],
                    key_val,
                    "You are running a quick connectivity smoke test. Output ONLY a concise 4-word motto.",
                    "Write a 4-word launch motto for founders.",
                    max_tokens=60,
                    timeout_seconds=15.0,
                )
                smoke_rows.append(
                    f"SN{SUBNET_REGISTRY[k].netuid} ({SUBNET_REGISTRY[k].name}): LIVE ({res.latency_ms:.0f} ms) -> {res.text}"
                )
            except Exception as exc:
                smoke_rows.append(f"SN{SUBNET_REGISTRY[k].netuid}: Error ({exc})")
        st.session_state["smoke_results"] = smoke_rows

    if st.session_state.get("smoke_results"):
        for line in st.session_state["smoke_results"]:
            if "LIVE" in line:
                st.success(line)
            else:
                st.warning(line)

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
            "<thead><tr><th>Service</th><th>Status</th><th>Check Type</th><th>Latency</th><th>HTTP</th><th>Checked At</th><th>Detail</th></tr></thead>"
            f'<tbody>{"".join(rows_html)}</tbody></table></div>',
            unsafe_allow_html=True,
        )

    st.markdown("---")
    st.subheader("2. On-Chain Finney RPC & Taostats Gamma Analytics")
    st.caption("Fetches live Bittensor Finney blocks, SN64 model pricing catalog, Gamma spend analytics, and published service URLs.")

    has_bt_sdk = importlib.util.find_spec("bittensor") is not None
    c1, c2 = st.columns(2)
    if c1.button("Fetch Live Finney Block & SN64 Models (Free)", use_container_width=True):
        with st.spinner("Querying Bittensor Finney mainnet & SN64 Chutes..."):
            fin_info, fin_msg, fin_ms = fetch_finney_chain_status()
            ch_rows, ch_msg, ch_ms = fetch_chutes_live_models()
        st.session_state["finney_info"] = fin_info
        st.session_state["finney_msg"] = f"{fin_msg} ({fin_ms:.0f} ms)"
        st.session_state["chutes_catalog"] = ch_rows
        st.session_state["chutes_msg"] = f"{ch_msg} ({ch_ms:.0f} ms)"

    if c2.button("Query Taostats Gamma Analytics & Service URLs", use_container_width=True):
        tao_key = get_api_key("TAOSTATS_API_KEY", runtime_keys)
        rows, msg, elapsed = fetch_gamma_services_via_taostats(tao_key)
        st.session_state["gamma_msg"] = f"{msg} ({elapsed:.0f} ms)" if elapsed else msg
        st.session_state["gamma_rows"] = rows

    if has_bt_sdk and st.button("Run Native bt.services.discover()", use_container_width=True):
        sdk_rows, sdk_msg = discover_via_bittensor_sdk()
        st.session_state["sdk_msg"] = sdk_msg
        st.session_state["sdk_rows"] = sdk_rows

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

    if "gamma_msg" in st.session_state:
        st.info(st.session_state["gamma_msg"])
        gamma_rows = st.session_state.get("gamma_rows") or []
        if gamma_rows:
            url_rows = [{k: v for k, v in r.items() if k != "record_type"} for r in gamma_rows if r.get("record_type") == "service_url"]
            spend_rows = [{k: v for k, v in r.items() if k != "record_type"} for r in gamma_rows if r.get("record_type") != "service_url"]
            if url_rows:
                st.markdown("**Published Gamma Service URLs (`/v1/gamma/service-urls`)**")
                st.dataframe(pd.DataFrame(url_rows), use_container_width=True, hide_index=True)
            if spend_rows:
                st.markdown("**Gamma Spend Analytics (`/v1/gamma/services`)**")
                st.dataframe(pd.DataFrame(spend_rows), use_container_width=True, hide_index=True)


def _render_settings_view(runtime_keys: dict[str, str]) -> None:
    st.subheader("Active Live Services (Ready Now)")
    st.caption("Keys entered here stay strictly in browser session memory. Local `.env` values are loaded automatically.")

    with st.form("settings_keys_form"):
        updated: dict[str, str] = {}
        for key in ("sybil", "heyditto"):
            spec = SUBNET_REGISTRY[key]
            env_set = bool(get_api_key(spec.env_key))
            label = f"SN{spec.netuid} · {spec.name} ({spec.env_key}) — {'✓ Ready in .env' if env_set else 'Not set'}"
            val = st.text_input(label, value=runtime_keys.get(spec.env_key, ""), type="password")
            if val.strip():
                updated[spec.env_key] = val.strip()

        tao_env = bool(get_api_key("TAOSTATS_API_KEY"))
        tao_val = st.text_input(
            f"Taostats Gamma API (TAOSTATS_API_KEY) — {'✓ Ready in .env' if tao_env else 'Free key at taostats.io/pro'}",
            value=runtime_keys.get("TAOSTATS_API_KEY", ""),
            type="password",
        )
        if tao_val.strip():
            updated["TAOSTATS_API_KEY"] = tao_val.strip()

        with st.expander("Optional / Paid-Balance Subnet Keys (SN22, SN64, SN19)", expanded=False):
            for key in ("desearch", "chutes", "nineteen"):
                spec = SUBNET_REGISTRY[key]
                env_set = bool(get_api_key(spec.env_key))
                label = f"SN{spec.netuid} · {spec.name} ({spec.env_key}) — {'Set in .env (requires account credit)' if env_set else 'Not set'}"
                val = st.text_input(label, value=runtime_keys.get(spec.env_key, ""), type="password")
                if val.strip():
                    updated[spec.env_key] = val.strip()

        if st.form_submit_button("Save Session Keys", type="primary"):
            st.session_state["runtime_keys"] = updated
            st.success("Session keys saved. You can run live workflows or check Network & Health.")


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
        '<div class="guide-card"><span class="guide-step">STEP 01 · PICK YOUR QUESTION</span>'
        '<h4 style="margin:4px 0 8px 0;">Describe Your Business Challenge</h4>'
        '<p style="color:#CBD5E1;font-size:0.86rem;line-height:1.6;">'
        'In <strong>Intelligence Studio</strong>, pick a sample preset or enter your product, target customers, and goal. '
        'Choose <strong>Live AI &amp; Visuals</strong> (ready via SN4 + SN118) or load the captured live run anytime.</p></div>'
        '<div class="guide-card"><span class="guide-step">STEP 02 · COMPARE INDEPENDENT AIs</span>'
        '<h4 style="margin:4px 0 8px 0;">Inspect the AI Arena</h4>'
        '<p style="color:#CBD5E1;font-size:0.86rem;line-height:1.6;">'
        'SubMesh runs two independent Bittensor AIs side-by-side (when 2+ keys are configured) and plots a '
        '<strong>5-axis Heuristic Radar Chart</strong> so you can compare strategies clearly.</p></div>'
        '<div class="guide-card"><span class="guide-step">STEP 03 · AUDIT PROOF &amp; COST</span>'
        '<h4 style="margin:4px 0 8px 0;">Verify Telemetry &amp; Costs</h4>'
        '<p style="color:#CBD5E1;font-size:0.86rem;line-height:1.6;">'
        'Open <strong>Evidence Library</strong> for source links and <strong>Execution Ledger</strong> to inspect '
        'response speeds, backup failovers, and 3-way cost accounting (<em>Actual / Estimated / Unknown</em>).</p></div>'
        '<div class="guide-card"><span class="guide-step">STEP 04 · SHARE THE BRIEF</span>'
        '<h4 style="margin:4px 0 8px 0;">Download PDF, HTML or Markdown</h4>'
        '<p style="color:#CBD5E1;font-size:0.86rem;line-height:1.6;">'
        'Use the colored <strong>⬇ PDF / HTML / Markdown</strong> bar at the top of any screen to download a '
        'complete action plan with personas, Arena scores, and Bittensor audit logs.</p></div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
    st.markdown(
        '<div class="sm-panel">'
        '<div class="kpi-label" style="margin-bottom:8px;">Status Badges Explained</div>'
        f'{status_pill("live")} &nbsp; Real live AI call succeeded &nbsp;&nbsp; '
        f'{status_pill("fallback_live")} &nbsp; Primary failed, backup AI took over &nbsp;&nbsp; '
        f'{status_pill("simulated")} &nbsp; Offline Demo Preview &nbsp;&nbsp; '
        f'{status_pill("error")} &nbsp; Live API failed'
        '</div>',
        unsafe_allow_html=True,
    )


def main() -> None:
    """Application entrypoint."""
    inject_theme()
    runtime_keys = _runtime_keys()
    _resolve_sn22_ready(runtime_keys)
    health_map: dict[str, SubnetHealthStatus] = st.session_state.get("health_map", {})
    result: SubMeshRunResult | None = st.session_state.get("last_result")

    configured_all = [k for k in SUBNET_REGISTRY if get_api_key(SUBNET_REGISTRY[k].env_key, runtime_keys)]
    any_live = len(configured_all) > 0
    mode_lbl = "LIVE READY" if any_live else "DEMO PREVIEW"
    page = render_sidebar_brand(mode_lbl, runtime_keys, health_map)
    if st.session_state.get("last_page") and st.session_state["last_page"] != page:
        st.session_state["last_banner"] = ""
    st.session_state["last_page"] = page

    page_meta = {
        "Intelligence Studio": (
            "SubMesh: One Question. Verified Action Plan.",
            "Ask one business question: SubMesh gathers live proof, compares independent Bittensor AIs side-by-side, and delivers an exportable plan.",
        ),
        "Subnet Arena": (
            "AI Comparison Arena",
            "Two independent Bittensor AIs answer the same question so you can compare quality, speed, and source support before deciding.",
        ),
        "Evidence Library": (
            "Verified Source Proof",
            "Every real web, X, and Reddit source found for your brief, with dates and clickable links.",
        ),
        "Execution Ledger": (
            "Full Audit & Cost Trail",
            "Every AI step, response speed, backup switch, and cost recorded transparently.",
        ),
        "Network & Health": (
            "Live Bittensor Network Status",
            "Verify real connection reachability, SN22 balance, live Finney blocks, and on-chain Gamma activity.",
        ),
        "Settings & Keys": (
            "API Keys & Configuration",
            "Add your Bittensor service keys securely for this session.",
        ),
        "How to Use": (
            "How to Use SubMesh",
            "Understand what SubMesh solves and run your first verified decision brief in 4 simple steps.",
        ),
    }
    title, sub = page_meta[page]
    render_top_header(title, sub, result, configured_count=len(configured_all))
    _render_export_bar(result)

    if page == "Intelligence Studio":
        _render_studio_view(runtime_keys)
    elif page == "Subnet Arena":
        _render_arena_view(result, runtime_keys)
    elif page == "Evidence Library":
        _render_evidence_view(result, runtime_keys)
    elif page == "Execution Ledger":
        _render_ledger_view(result, runtime_keys)
    elif page == "Network & Health":
        _render_network_view(runtime_keys, health_map)
    elif page == "Settings & Keys":
        _render_settings_view(runtime_keys)
    elif page == "How to Use":
        _render_how_to_use_view()


if __name__ == "__main__":
    main()
