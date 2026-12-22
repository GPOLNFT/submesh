"""Reusable HTML/SVG SaaS UI components for SubMesh."""

from __future__ import annotations

import html
import math
import streamlit as st

from config import SUBNET_REGISTRY, get_api_key
from pipeline.schemas import ArenaComparison, SearchSignal, SubMeshRunResult
from pipeline.scoring import classify_signal_freshness
from subnets.health import SubnetHealthStatus

_STATUS_PILL_CLASS = {
    "live": "sm-pill-cyan",
    "cyan": "sm-pill-cyan",
    "violet": "sm-pill-violet",
    "verified_live": "sm-pill-cyan",
    "fallback_live": "sm-pill-amber",
    "no_balance": "sm-pill-amber",
    "simulated": "sm-pill-slate",
    "skipped": "sm-pill-slate",
    "auth_error": "sm-pill-rose",
    "offline": "sm-pill-rose",
    "error": "sm-pill-rose",
    "no_key": "sm-pill-slate",
}


def status_pill(status: str, label: str | None = None) -> str:
    """Return an HTML status pill badge."""
    cls = _STATUS_PILL_CLASS.get(status, "sm-pill-slate")
    text = label or status.replace("_", " ").upper()
    return f'<span class="sm-pill {cls}">{html.escape(text)}</span>'


def render_sidebar_brand(mode_label: str, runtime_keys: dict[str, str], health_map: dict[str, SubnetHealthStatus]) -> str:
    """Render branded left navigation sidebar and real subnet health indicators."""
    st.sidebar.markdown(
        '<div style="display:flex;align-items:center;gap:10px;padding:4px 0 12px 0;">'
        '<svg width="32" height="32" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<rect width="36" height="36" rx="10" fill="#172434" stroke="#25D9CE" stroke-width="1.4"/>'
        '<circle cx="11" cy="18" r="3" fill="#25D9CE"/><circle cx="25" cy="11" r="3" fill="#9875F5"/>'
        '<circle cx="25" cy="25" r="3" fill="#25D9CE"/>'
        '<path d="M13.5 16.5L22.5 12.2M13.5 19.5L22.5 23.8" stroke="#94A3B8" stroke-width="1.6"/>'
        '</svg>'
        '<div><div style="font-weight:700;font-size:1.05rem;color:#F8FAFC;letter-spacing:0.04em;">SUBMESH</div>'
        f'<div style="font-size:0.72rem;color:#25D9CE;">● {html.escape(mode_label)}</div></div>'
        '</div>',
        unsafe_allow_html=True,
    )

    page = st.sidebar.radio(
        "Workspace Navigation",
        options=[
            "Intelligence Studio",
            "Subnet Arena",
            "Evidence Library",
            "Execution Ledger",
            "Network & Health",
            "Settings & Keys",
            "How to Use",
        ],
        label_visibility="collapsed",
    )

    st.sidebar.markdown("---")
    st.sidebar.markdown(
        '<div style="font-size:0.72rem;color:#94A3B8;text-transform:uppercase;letter-spacing:0.06em;margin-bottom:8px;">'
        'Connected Services</div>',
        unsafe_allow_html=True,
    )
    for key in ("sybil", "heyditto", "desearch", "chutes", "nineteen"):
        spec = SUBNET_REGISTRY[key]
        h = health_map.get(spec.key)
        if h:
            lbl_map = {
                "verified_live": "Live",
                "no_balance": "No Balance",
                "auth_error": "Auth Error",
                "offline": "Offline",
                "no_key": "No Key",
            }
            pill = status_pill(h.status, lbl_map.get(h.status, h.status))
        elif get_api_key(spec.env_key, runtime_keys):
            pill = status_pill("violet", "Key Set")
        elif key == "nineteen":
            pill = status_pill("cyan", "Free RPC")
        else:
            pill = status_pill("no_key", "Not Set")

        st.sidebar.markdown(
            f'<div class="health-item"><span><strong>SN{spec.netuid}</strong> {html.escape(spec.name)}</span>{pill}</div>',
            unsafe_allow_html=True,
        )

    return page


def render_top_header(
    page_title: str,
    subtitle: str,
    result: SubMeshRunResult | None,
    *,
    configured_count: int = 0,
) -> None:
    """Render top Command Center header and 4 uniform KPI cards."""
    if result:
        ai_cnt = len(result.distinct_live_netuids)
        has_anchor = bool(result.chain_anchor and result.chain_anchor.status == "live")
        if ai_cnt:
            pill_lbl = f"{ai_cnt} Live AI + Anchor" if has_anchor else f"{ai_cnt} Live AI Subnets"
            badge = status_pill("live", pill_lbl)
        else:
            badge = status_pill(
                "error" if result.errors else "simulated",
                f"{result.request.execution_mode.upper()} Mode",
            )
    else:
        badge = status_pill("cyan", "Track 3 SubMesh")

    st.markdown(
        f'<div class="sm-header">'
        f'<div><span class="sm-pill sm-pill-cyan">SUBMESH BITTENSOR COMMAND CENTER</span>'
        f'<h1>{html.escape(page_title)}</h1><p>{html.escape(subtitle)}</p></div>'
        f'<div>{badge}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    if not result:
        key_state = f"{configured_count} / 5 Keys" if configured_count else "0 / 5 Keys"
        key_sub = "Ready for live AI" if configured_count else "Add keys or run Demo"
        cards = [
            ("Configured Keys", key_state, key_sub),
            ("Source Proof", "SN22 Optional", "Checks live web & social proof"),
            ("Backup Routing", "Auto-Failover", "Switches AI if one times out"),
            ("Outputs", "PDF / HTML / MD", "Shareable brief + audit trail"),
        ]
    else:
        failovers = sum(1 for t in result.telemetry if t.routing_path == "fallback")
        is_demo = result.request.execution_mode == "demo"
        proof_lbl = (
            "Live Web Verified"
            if result.evidence_status == "verified_live"
            else "Simulated (Demo)"
            if result.evidence_status == "simulated"
            else "No Web Search"
        )
        speed_val = "~35 ms (demo)" if is_demo else f"{result.total_latency_ms / 1000:.1f}s"
        speed_sub = "Instant offline preview" if is_demo else (f"{failovers} backup switch" if failovers else "Primary path succeeded")
        has_anchor = bool(result.chain_anchor and result.chain_anchor.status == "live")
        ai_val = "Demo Preview" if is_demo else f"{len(result.distinct_live_netuids)} Live AI"
        ai_sub_parts = [", ".join(f"SN{n}" for n in result.distinct_live_netuids) or "None live"]
        if not is_demo and has_anchor and result.chain_anchor is not None:
            ai_sub_parts.append(f"SN{result.chain_anchor.netuid} Anchor")
        ai_sub = "Offline sample" if is_demo else " | ".join(ai_sub_parts)
        source_sub = "3 demo sources" if is_demo else (f"{len(result.signals)} live sources" if result.signals else "AI reasoning only")
        cards = [
            ("Status", f"{result.request.execution_mode.upper()}", f"Cost: {result.cost_summary.display_label()}"),
            ("Bittensor AIs", ai_val, ai_sub),
            ("Speed", speed_val, speed_sub),
            ("Source Proof", proof_lbl, source_sub),
        ]

    cards_html = "".join(
        f'<div class="kpi-card"><div class="kpi-label">{html.escape(lbl)}</div>'
        f'<div class="kpi-value">{html.escape(val)}</div>'
        f'<div class="kpi-sub">{html.escape(sub)}</div></div>'
        for lbl, val, sub in cards
    )
    st.markdown(
        f'<div class="sm-kpi-grid">{cards_html}</div>',
        unsafe_allow_html=True,
    )


def _node_style(status: str | None) -> tuple[str, str]:
    """Map real telemetry status to (stroke_hex, label_text)."""
    mapping = {
        "live": ("#25D9CE", "LIVE"),
        "fallback_live": ("#FBBF24", "FALLBACK"),
        "simulated": ("#94A3B8", "DEMO"),
        "error": ("#FB7185", "ERROR"),
        "skipped": ("#475569", "SKIPPED"),
    }
    return mapping.get(status or "", ("#475569", "IDLE"))


def render_animated_network_map(result: SubMeshRunResult) -> None:
    """Render an execution graph driven directly by real per-subnet telemetry."""
    by_netuid = {t.netuid: t for t in result.telemetry}
    pub_web = by_netuid.get(0)
    sn22 = by_netuid.get(22)
    from config import SUBNET_REGISTRY

    primary_netuid = SUBNET_REGISTRY[result.request.primary_llm_subnet].netuid
    arena_or_fb = [
        t.netuid
        for t in result.telemetry
        if t.netuid not in {0, 22, 18, primary_netuid} and t.routing_path in {"arena", "fallback"}
    ]
    if not arena_or_fb:
        arena_or_fb = [t.netuid for t in result.telemetry if t.netuid not in {0, 22, 18, primary_netuid}]
    fallback_netuid = arena_or_fb[0] if arena_or_fb else (64 if primary_netuid == 4 else 19)
    sn_pri = by_netuid.get(primary_netuid)
    sn_sec = by_netuid.get(fallback_netuid)
    sn18 = by_netuid.get(18) or (by_netuid.get(118) if any("Hero Visual" in t.step_name for t in result.telemetry) else None)

    ev_node = pub_web if (pub_web and pub_web.status in {"live", "fallback_live"}) else sn22
    ev_title = "Web Proof" if (pub_web and pub_web.status in {"live", "fallback_live"}) else "SN22"
    ev_sub = "HN + GitHub" if (pub_web and pub_web.status in {"live", "fallback_live"}) else "DeSearch"

    c22, l22 = _node_style(ev_node.status if ev_node else None)
    cp, lp = _node_style(sn_pri.status if sn_pri else None)
    cs, ls = _node_style(sn_sec.status if sn_sec else None)
    c18, l18 = _node_style(sn18.status if sn18 else ("live" if result.brief else "error" if result.errors else None))

    lat22 = f"{ev_node.latency_ms:.0f} ms" if ev_node else "—"
    latp = f"{sn_pri.latency_ms:.0f} ms" if sn_pri else "—"
    lats = f"{sn_sec.latency_ms:.0f} ms" if sn_sec else "—"
    lat18 = f"{sn18.latency_ms:.0f} ms" if sn18 else ("Export" if result.brief else "Halted")
    vis_net = f"SN{sn18.netuid}" if sn18 else "Export"

    used_fallback = any(t.routing_path == "fallback" and t.netuid > 0 for t in result.telemetry)
    p_cls = "flow-anim" if sn_pri and sn_pri.status in {"live", "simulated"} else ""
    s_cls = "flow-anim" if sn_sec and sn_sec.status in {"live", "fallback_live", "simulated"} else ""
    e22_cls = "flow-anim" if ev_node and ev_node.status in {"live", "fallback_live", "simulated"} else ""

    caption = (
        f"Execution Graph — Failover Activated (SN{primary_netuid} -> SN{fallback_netuid})"
        if used_fallback
        else f"Execution Graph — {result.request.execution_mode.upper()} Mode (Evidence: {result.evidence_status})"
    )

    svg_html = "\n".join(
        [
            '<div class="sm-canvas">',
            '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;flex-wrap:wrap;gap:8px;">',
            f'<span style="font-weight:600;color:#F8FAFC;">● {html.escape(caption)}</span>',
            '<span style="font-size:0.78rem;color:#94A3B8;">',
            '<span style="color:#2DD4BF;">● Live</span> &nbsp; <span style="color:#FBBF24;">● Fallback</span> &nbsp; <span style="color:#FB7185;">● Error</span> &nbsp; <span style="color:#94A3B8;">● Demo/Idle</span>',
            '</span></div>',
            '<svg viewBox="0 0 920 175" width="100%" height="175" xmlns="http://www.w3.org/2000/svg">',
            f'<path class="{e22_cls}" d="M 145 88 C 190 88, 195 88, 240 88" stroke="{c22}" stroke-width="2.6" fill="none"/>',
            f'<path class="{p_cls}" d="M 395 88 C 445 88, 445 48, 495 48" stroke="{cp}" stroke-width="2.8" fill="none"/>',
            f'<path class="{s_cls}" d="M 395 88 C 445 88, 445 130, 495 130" stroke="{cs}" stroke-width="2.4" fill="none"/>',
            f'<path class="{p_cls}" d="M 660 48 C 705 48, 705 88, 750 88" stroke="{cp}" stroke-width="2.4" fill="none"/>',
            f'<path class="{s_cls}" d="M 660 130 C 705 130, 705 88, 750 88" stroke="{cs}" stroke-width="2.4" fill="none"/>',
            '<rect x="15" y="56" width="130" height="64" rx="12" fill="#172434" stroke="#2DD4BF" stroke-width="1.5"/>',
            '<text x="80" y="83" fill="#F8FAFC" font-size="13" font-weight="600" text-anchor="middle">Decision Prompt</text>',
            f'<text x="80" y="103" fill="#94A3B8" font-size="11" text-anchor="middle">{html.escape(result.request.business_name[:16])}</text>',
            f'<rect x="240" y="56" width="155" height="64" rx="12" fill="#172434" stroke="{c22}" stroke-width="1.7"/>',
            f'<text x="317" y="83" fill="#F8FAFC" font-size="13" font-weight="600" text-anchor="middle">{html.escape(ev_title)} · {html.escape(l22)}</text>',
            f'<text x="317" y="103" fill="{c22}" font-size="11" text-anchor="middle">{html.escape(ev_sub)} ({html.escape(lat22)})</text>',
            f'<rect x="495" y="16" width="165" height="62" rx="12" fill="#172434" stroke="{cp}" stroke-width="1.7"/>',
            f'<text x="577" y="42" fill="#F8FAFC" font-size="13" font-weight="600" text-anchor="middle">SN{primary_netuid} · {html.escape(lp)}</text>',
            f'<text x="577" y="61" fill="{cp}" font-size="11" text-anchor="middle">Primary ({html.escape(latp)})</text>',
            f'<rect x="495" y="99" width="165" height="62" rx="12" fill="#172434" stroke="{cs}" stroke-width="1.5"/>',
            f'<text x="577" y="125" fill="#F8FAFC" font-size="13" font-weight="600" text-anchor="middle">SN{fallback_netuid} · {html.escape(ls)}</text>',
            f'<text x="577" y="144" fill="{cs}" font-size="11" text-anchor="middle">Secondary ({html.escape(lats)})</text>',
            f'<rect x="750" y="56" width="155" height="64" rx="12" fill="#172434" stroke="{c18}" stroke-width="1.5"/>',
            f'<text x="827" y="83" fill="#F8FAFC" font-size="13" font-weight="600" text-anchor="middle">{html.escape(vis_net)} · {html.escape(l18)}</text>',
            f'<text x="827" y="103" fill="{c18}" font-size="11" text-anchor="middle">Visual &amp; Brief ({html.escape(lat18)})</text>',
            '</svg></div>',
        ]
    )
    st.markdown(svg_html, unsafe_allow_html=True)


def render_evidence_cards(signals: list[SearchSignal]) -> None:
    """Render retrieved SN22 evidence signals as responsive glass cards."""
    if not signals:
        st.warning("No evidence signals were retrieved in this run.")
        return

    cards_html = []
    for sig in signals:
        src_badge = status_pill("live" if sig.source == "web" else "fallback_live" if sig.source == "x" else "simulated", sig.source.upper())
        cat_map = {
            "commercial": ("cyan", "COMMERCIAL"),
            "oss": ("violet", "OSS REPO"),
            "community": ("fallback_live", "COMMUNITY"),
        }
        cat_badge = (
            " " + status_pill(*cat_map[sig.category])
            if sig.category in cat_map
            else ""
        )
        fresh_label, fresh_tone = classify_signal_freshness(sig.published_at)
        fresh_badge = " " + status_pill(fresh_tone, fresh_label)
        link_html = (
            f'<a href="{html.escape(sig.url)}" target="_blank">Open Source ↗</a>'
            if sig.url
            else "<span>No URL</span>"
        )
        cards_html.append(
            f'<div class="ev-card">'
            f'<div>{src_badge}{cat_badge}{fresh_badge}</div>'
            f'<div class="ev-title">{html.escape(sig.title)}</div>'
            f'<div class="ev-snippet">{html.escape(sig.snippet)}</div>'
            f'<div class="ev-meta"><span>Date: {html.escape(sig.published_at or "n/a")}</span>{link_html}</div>'
            f'</div>'
        )
    st.markdown(f'<div class="sm-grid-2">{"".join(cards_html)}</div>', unsafe_allow_html=True)


def _radar_polygon_points(ratios: list[float], cx: float, cy: float, radius: float) -> str:
    """Compute SVG polygon vertex points for 5-axis radar chart."""
    pts: list[str] = []
    n = len(ratios)
    for i, r in enumerate(ratios):
        angle = -math.pi / 2 + (2 * math.pi * i / n)
        rr = max(0.05, min(1.0, r)) * radius
        pts.append(f"{cx + rr * math.cos(angle):.1f},{cy + rr * math.sin(angle):.1f}")
    return " ".join(pts)


def _render_arena_radar_svg(arena: ArenaComparison) -> str:
    """Build a crisp 5-axis SVG Radar Chart comparing SN64 vs SN19 (NeoSignal style)."""
    p = arena.primary_score
    s = arena.secondary_score
    if not (p and s):
        return ""

    cx, cy, radius = 150.0, 145.0, 92.0
    axes = [
        ("Evidence", p.evidence_support / 30.0, s.evidence_support / 30.0),
        ("Problem", p.problem_solving / 25.0, s.problem_solving / 25.0),
        ("Action", p.actionability / 20.0, s.actionability / 20.0),
        ("Audience", p.audience_fit / 15.0, s.audience_fit / 15.0),
        ("Originality", p.originality / 10.0, s.originality / 10.0),
    ]
    rings = [
        f'<polygon points="{_radar_polygon_points([k] * 5, cx, cy, radius)}" fill="none" stroke="rgba(148,163,184,0.18)" stroke-width="1"/>'
        for k in (0.25, 0.5, 0.75, 1.0)
    ]
    spokes: list[str] = []
    labels: list[str] = []
    for i, (lbl, _, _) in enumerate(axes):
        angle = -math.pi / 2 + (2 * math.pi * i / 5)
        x2 = cx + radius * math.cos(angle)
        y2 = cy + radius * math.sin(angle)
        lx = cx + (radius + 22) * math.cos(angle)
        ly = cy + (radius + 18) * math.sin(angle) + 4
        spokes.append(f'<line x1="{cx}" y1="{cy}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="rgba(148,163,184,0.22)" stroke-width="1"/>')
        labels.append(f'<text x="{lx:.1f}" y="{ly:.1f}" fill="#CBD5E1" font-size="11" text-anchor="middle">{html.escape(lbl)}</text>')

    pts_a = _radar_polygon_points([a[1] for a in axes], cx, cy, radius)
    pts_b = _radar_polygon_points([a[2] for a in axes], cx, cy, radius)

    return (
        '<svg viewBox="0 0 300 290" width="100%" height="260" xmlns="http://www.w3.org/2000/svg">'
        + "".join(rings)
        + "".join(spokes)
        + f'<polygon points="{pts_a}" fill="rgba(37,217,206,0.22)" stroke="#25D9CE" stroke-width="2.2"/>'
        + f'<polygon points="{pts_b}" fill="rgba(152,117,245,0.22)" stroke="#9875F5" stroke-width="2.2"/>'
        + "".join(labels)
        + "</svg>"
    )


def render_arena_visual_comparison(arena: ArenaComparison) -> None:
    """Render visual heuristic radar chart, score bars, and side-by-side strategy panels."""
    if arena.recommended_winner:
        if arena.recommended_winner.startswith("Near-Tie"):
            st.info(f"Arena Result (Rule-Based Heuristic): **{arena.recommended_winner}**. Review both strategies below.")
        else:
            st.success(f"Recommended Strategy (Rule-Based Heuristic): **{arena.recommended_winner}**")

    if arena.primary_score and arena.secondary_score:
        p = arena.primary_score
        s = arena.secondary_score
        metrics = [
            ("Evidence Support (30)", p.evidence_support, s.evidence_support, 30.0),
            ("Problem Solving (25)", p.problem_solving, s.problem_solving, 25.0),
            ("Actionability (20)", p.actionability, s.actionability, 20.0),
            ("Audience Fit (15)", p.audience_fit, s.audience_fit, 15.0),
            ("Originality (10)", p.originality, s.originality, 10.0),
        ]
        bars_html = []
        for label, va, vb, max_v in metrics:
            pa = min(100.0, (va / max_v) * 100.0)
            pb = min(100.0, (vb / max_v) * 100.0)
            bars_html.append(
                f'<div style="margin-bottom:8px;">'
                f'<div style="display:flex;justify-content:space-between;font-size:0.8rem;color:#CBD5E1;">'
                f'<span>{html.escape(label)}</span>'
                f'<span class="mono">SN{arena.primary_netuid}: {va:.1f} &nbsp;|&nbsp; SN{arena.secondary_netuid}: {vb:.1f}</span>'
                f'</div>'
                f'<div class="bar-track"><div class="bar-fill-a" style="width:{pa:.1f}%;"></div></div>'
                f'<div class="bar-track"><div class="bar-fill-b" style="width:{pb:.1f}%;"></div></div>'
                f'</div>'
            )
        r_col, b_col = st.columns([1, 1.5])
        with r_col:
            st.markdown(
                f'<div class="sm-panel" style="min-height:335px;">'
                f'<div style="font-weight:600;margin-bottom:6px;color:#F8FAFC;">'
                f'Arena Radar — <span style="color:#2DD4BF;">SN{arena.primary_netuid}</span> vs '
                f'<span style="color:#818CF8;">SN{arena.secondary_netuid}</span></div>'
                f'{_render_arena_radar_svg(arena)}</div>',
                unsafe_allow_html=True,
            )
        with b_col:
            st.markdown(
                f'<div class="sm-panel" style="min-height:335px;">'
                f'<div style="font-weight:600;margin-bottom:10px;color:#F8FAFC;">'
                f'Visual Criteria Breakdown — '
                f'<span style="color:#2DD4BF;">■ SN{arena.primary_netuid} ({p.total_score}/100)</span> &nbsp;'
                f'<span style="color:#818CF8;">■ SN{arena.secondary_netuid} ({s.total_score}/100)</span>'
                f'</div>{"".join(bars_html)}</div>',
                unsafe_allow_html=True,
            )

    c1, c2 = st.columns(2)
    for col, title, status, model, lat, output, score in [
        (c1, f"SN{arena.primary_netuid} · {arena.primary_subnet}", arena.primary_status, arena.primary_model, arena.primary_latency_ms, arena.primary_output, arena.primary_score),
        (c2, f"SN{arena.secondary_netuid} · {arena.secondary_subnet}", arena.secondary_status, arena.secondary_model, arena.secondary_latency_ms, arena.secondary_output, arena.secondary_score),
    ]:
        clean_output = output.lstrip("#* ").strip()
        with col:
            score_line = f"{score.total_score}/100" if score else "Not scored (error)"
            st.markdown(
                f'<div class="sm-panel">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;">'
                f'<strong>{html.escape(title)}</strong>{status_pill(status)}'
                f'</div>'
                f'<div style="font-size:0.78rem;color:#94A3B8;margin:6px 0 10px 0;" class="mono">'
                f'{html.escape(model)} · {lat:.1f} ms · Score: {html.escape(score_line)}'
                f'</div>'
                f'{(f"<div style=color:#94A3B8;font-size:0.75rem;margin-bottom:8px;>{html.escape(score.rationale)}</div>" if score else "")}'
                f'<div style="font-size:0.88rem;color:#E2E8F0;white-space:pre-wrap;">{html.escape(clean_output)}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )


def render_telemetry_table(result: SubMeshRunResult) -> None:
    """Render styled HTML Execution Telemetry Ledger with status pills."""
    rows_html = []
    for t in result.telemetry:
        if t.cost_status == "actual" and t.cost_usd is not None:
            cost_str = f"${t.cost_usd:.4f} (actual)"
        elif t.cost_status == "estimated" and t.cost_usd is not None:
            cost_str = f"~${t.cost_usd:.4f} (est.)"
        else:
            cost_str = "Unknown"
        tok_str = str(t.tokens_used) if t.tokens_used is not None else "—"
        rows_html.append(
            "<tr>"
            f"<td>{html.escape(t.step_name)}</td>"
            f"<td><strong>SN{t.netuid}</strong> · {html.escape(t.subnet_name)}</td>"
            f'<td class="mono">{html.escape(t.model_or_endpoint)}</td>'
            f'<td class="mono">{t.latency_ms:.1f} ms</td>'
            f'<td class="mono">{tok_str}</td>'
            f'<td class="mono">{html.escape(cost_str)}</td>'
            f"<td>{html.escape(t.routing_path)}</td>"
            f"<td>{status_pill(t.status)}</td>"
            f'<td style="color:#94A3B8;">{html.escape(t.detail)}</td>'
            "</tr>"
        )
    st.markdown(
        '<div class="sm-table-wrap"><table class="sm-table">'
        "<thead><tr><th>Step</th><th>Subnet</th><th>Model / Endpoint</th><th>Latency</th>"
        "<th>Tokens</th><th>Cost</th><th>Path</th><th>Status</th><th>Detail</th></tr></thead>"
        f'<tbody>{"".join(rows_html)}</tbody></table></div>',
        unsafe_allow_html=True,
    )
