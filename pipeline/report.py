"""Exportable Markdown, HTML, and PDF Evidence-to-Action briefing generators."""

from __future__ import annotations

from datetime import datetime, timezone
import html
from pathlib import Path
from fpdf import FPDF

from pipeline.schemas import SubMeshRunResult

_UNICODE_FONT_CANDIDATES: list[tuple[str, str | None]] = [
    (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
    (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
]

_TR_MAP = str.maketrans(
    {
        "ğ": "g",
        "Ğ": "G",
        "ü": "u",
        "Ü": "U",
        "ş": "s",
        "Ş": "S",
        "ı": "i",
        "İ": "I",
        "ö": "o",
        "Ö": "O",
        "ç": "c",
        "Ç": "C",
        "—": "-",
        "–": "-",
        "’": "'",
        "‘": "'",
        "“": '"',
        "”": '"',
        "→": "->",
        "↔": "<->",
        "•": "*",
    }
)


def _find_unicode_ttf() -> tuple[str, str | None] | None:
    for regular, bold in _UNICODE_FONT_CANDIDATES:
        if Path(regular).exists():
            return regular, bold if (bold and Path(bold).exists()) else None
    return None


def _pdf_safe(text: str, *, unicode_font_active: bool) -> str:
    """Keep full Unicode when a TTF font is loaded, stripping glyphs missing from TTF metrics."""
    cleaned = text.replace("⚠️", "[!]").replace("⚠", "[!]").replace("\ufe0f", "")
    if unicode_font_active:
        return cleaned
    translated = cleaned.translate(_TR_MAP)
    return translated.encode("latin-1", "replace").decode("latin-1")


def _export_timestamp(result: SubMeshRunResult) -> str:
    if result.telemetry:
        return result.telemetry[-1].timestamp
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def render_markdown_report(result: SubMeshRunResult) -> str:
    """Render a complete portable Markdown brief with personas, Arena, and telemetry."""
    req = result.request
    b = result.brief
    live_str = ", ".join(f"SN{n}" for n in result.distinct_live_netuids) or "None (Demo/Skipped)"
    gen_at = _export_timestamp(result)

    lines: list[str] = [
        f"# SubMesh Action Brief: {req.business_name}",
        "",
        f"- **Generated At:** {gen_at}",
        f"- **Execution Mode:** {req.execution_mode.upper()}",
        f"- **Evidence Status:** {result.evidence_status.upper()}",
        f"- **Target Audience:** {req.target_audience}",
        f"- **Stage / Budget:** {req.budget_note}",
        f"- **Total Runtime:** {result.total_latency_ms:.0f} ms",
        f"- **Cost Accounting:** {result.cost_summary.display_label()}",
        f"- **Live AI Subnets Used:** {live_str}",
        *(
            [f"- **Chain Anchor:** SN{result.chain_anchor.netuid} ({result.chain_anchor.subnet_name}) [{result.chain_anchor.status}]"]
            if result.chain_anchor
            else []
        ),
        *(
            [f"- **SN64 Model Catalog:** {result.sn64_catalog_summary}"]
            if result.sn64_catalog_summary
            else []
        ),
        "",
    ]

    if result.evidence_status == "unavailable" and b is not None:
        lines.extend(
            [
                "> **WARNING (UNGROUNDED BRIEF):** Live SN22 web search was not used or was unavailable for this run. "
                "Verify claims below before acting.",
                "",
            ]
        )

    if result.errors:
        lines.extend(["## Execution Errors", *[f"- {err}" for err in result.errors], ""])

    if b:
        lines.extend(
            [
                "## Executive Summary",
                b.executive_summary,
                "",
                "## Positioning Statement",
                f"> {b.positioning_statement}",
                "",
                "## Target Personas",
                *[f"- {p}" for p in b.target_personas],
                "",
                "## Market Opportunities",
                *[f"- {item}" for item in b.market_opportunities],
                "",
                "## Competitor Gaps",
                *[f"- {item}" for item in b.competitor_gaps],
                "",
                "## Social Launch Posts",
                *[f"1. {post}" for post in b.social_posts],
                "",
                "## Ad Angles",
                *[f"- {angle}" for angle in b.ad_angles],
                "",
                "## 7-Day Execution Plan",
                *[f"- {day}" for day in b.seven_day_plan],
                "",
            ]
        )
        if b.cited_urls:
            lines.extend(["## Cited Evidence URLs", *[f"- {u}" for u in b.cited_urls], ""])
        if b.related_urls:
            lines.extend(["## Related Verified Sources", *[f"- {u}" for u in b.related_urls], ""])

    if result.arena:
        a = result.arena
        p_pts = f"{a.primary_score.total_score}/100" if a.primary_score else "N/A"
        s_pts = f"{a.secondary_score.total_score}/100" if a.secondary_score else "N/A"
        lines.extend(
            [
                "## Subnet Arena Comparison",
                f"- **Recommended Winner (Heuristic Score):** {a.recommended_winner or 'N/A'}",
                f"- **SN{a.primary_netuid} ({a.primary_subnet}):** {p_pts} | {a.primary_latency_ms:.0f} ms | `{a.primary_status}`",
                "",
                a.primary_output,
                "",
                f"- **SN{a.secondary_netuid} ({a.secondary_subnet}):** {s_pts} | {a.secondary_latency_ms:.0f} ms | `{a.secondary_status}`",
                "",
                a.secondary_output,
                "",
            ]
        )

    lines.append("## Live Market Evidence (SN22)")
    if result.signals:
        for sig in result.signals:
            meta = " | ".join(part for part in [sig.url, sig.published_at] if part)
            meta_str = f" ({meta})" if meta else ""
            lines.append(f"- **[{sig.source.upper()}] {sig.title}**{meta_str}: {sig.snippet}")
    else:
        lines.append("- No live web signals attached.")

    lines.extend(
        [
            "",
            "## Bittensor Execution Telemetry Ledger",
            "| Step | Subnet | Netuid | Model / Endpoint | Latency (ms) | Cost | Path | Status |",
            "| --- | --- | --- | --- | ---: | ---: | --- | --- |",
        ]
    )
    for t in result.telemetry:
        cost_str = f"${t.cost_usd:.4f} ({t.cost_status})" if t.cost_usd is not None else t.cost_status
        lines.append(
            f"| {t.step_name} | {t.subnet_name} | SN{t.netuid} | `{t.model_or_endpoint}` | "
            f"{t.latency_ms:.1f} | {cost_str} | {t.routing_path} | {t.status} |"
        )

    return "\n".join(lines)


def render_html_report(result: SubMeshRunResult) -> str:
    """Render a standalone, print-friendly HTML brief with full Arena, personas, and telemetry."""
    esc = html.escape
    req = result.request
    b = result.brief
    gen_at = _export_timestamp(result)

    def _li(items: list[str]) -> str:
        return "".join(f"<li>{esc(item)}</li>" for item in items)

    telemetry_rows = "".join(
        "<tr>"
        f"<td>{esc(t.step_name)}</td>"
        f"<td>{esc(t.subnet_name)}</td>"
        f"<td><strong>SN{t.netuid}</strong></td>"
        f"<td><code>{esc(t.model_or_endpoint)}</code></td>"
        f"<td>{t.latency_ms:.1f} ms</td>"
        f"<td>{esc(('$' + f'{t.cost_usd:.4f} ({t.cost_status})') if t.cost_usd is not None else t.cost_status)}</td>"
        f"<td>{esc(t.routing_path)}</td>"
        f"<td>{esc(t.status)}</td>"
        "</tr>"
        for t in result.telemetry
    )

    signals_html = "".join(
        f"<li><strong>[{esc(s.source.upper())}] {esc(s.title)}</strong> "
        f"<em>({esc(s.published_at or 'n/a')})</em>: {esc(s.snippet)} "
        f"{(f'<br><small>{esc(s.url)}</small>' if s.url else '')}</li>"
        for s in result.signals
    )

    live_badges = (
        ", ".join(f"SN{n}" for n in result.distinct_live_netuids)
        if result.distinct_live_netuids
        else f"{req.execution_mode.upper()} mode (0 live subnets)"
    )

    brief_html = ""
    if b:
        cited_html = f"<h2>Cited Evidence URLs</h2><ul>{_li(b.cited_urls)}</ul>" if b.cited_urls else ""
        related_html = f"<h2>Related Verified Sources</h2><ul>{_li(b.related_urls)}</ul>" if b.related_urls else ""
        personas_html = f"<h2>Target Personas</h2><ul>{_li(b.target_personas)}</ul>" if b.target_personas else ""
        brief_html = f"""
        <h2>Executive Summary</h2>
        <p>{esc(b.executive_summary)}</p>
        <h2>Positioning Statement</h2>
        <blockquote>{esc(b.positioning_statement)}</blockquote>
        {personas_html}
        <h2>Market Opportunities</h2>
        <ul>{_li(b.market_opportunities)}</ul>
        <h2>Competitor Gaps</h2>
        <ul>{_li(b.competitor_gaps)}</ul>
        <h2>Social Launch Posts</h2>
        <ol>{_li(b.social_posts)}</ol>
        <h2>Ad Angles</h2>
        <ul>{_li(b.ad_angles)}</ul>
        <h2>7-Day Execution Plan</h2>
        <ul>{_li(b.seven_day_plan)}</ul>
        {cited_html}
        {related_html}
        """

    arena_html = ""
    if result.arena:
        a = result.arena
        p_pts = f"{a.primary_score.total_score}/100" if a.primary_score else "N/A"
        s_pts = f"{a.secondary_score.total_score}/100" if a.secondary_score else "N/A"
        arena_html = f"""
        <h2>Subnet Arena Comparison</h2>
        <p><strong>Recommended Winner (Heuristic):</strong> {esc(a.recommended_winner or 'N/A')}</p>
        <p><strong>SN{a.primary_netuid} ({esc(a.primary_subnet)})</strong> [{esc(p_pts)} | {a.primary_latency_ms:.0f} ms]</p>
        <pre style="white-space:pre-wrap;background:#f8fafc;padding:12px;border-radius:6px;border:1px solid #e2e8f0;">{esc(a.primary_output)}</pre>
        <p><strong>SN{a.secondary_netuid} ({esc(a.secondary_subnet)})</strong> [{esc(s_pts)} | {a.secondary_latency_ms:.0f} ms]</p>
        <pre style="white-space:pre-wrap;background:#f8fafc;padding:12px;border-radius:6px;border:1px solid #e2e8f0;">{esc(a.secondary_output)}</pre>
        """

    errors_html = f"<h2>Execution Errors</h2><ul>{_li(result.errors)}</ul>" if result.errors else ""
    ungrounded_html = (
        '<div style="background:#fffbeb;border:1px solid #f59e0b;border-left:4px solid #d97706;'
        'padding:12px 16px;border-radius:6px;margin-bottom:18px;color:#92400e;">'
        '<strong>WARNING (UNGROUNDED BRIEF):</strong> Live SN22 web search was not used or was unavailable. '
        'Verify claims before acting.</div>'
        if (result.evidence_status == "unavailable" and b is not None)
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>SubMesh Brief - {esc(req.business_name)}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; max-width: 940px; margin: 40px auto; padding: 0 20px; color: #0f172a; line-height: 1.6; }}
    h1 {{ border-bottom: 2px solid #2DD4BF; padding-bottom: 8px; }}
    h2 {{ margin-top: 28px; color: #0f4c5c; }}
    .meta {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px 18px; margin-bottom: 24px; }}
    blockquote {{ border-left: 4px solid #2DD4BF; margin: 12px 0; padding: 8px 16px; background: #f0fdfa; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 13px; }}
    th, td {{ border: 1px solid #cbd5e1; padding: 8px 10px; text-align: left; }}
    th {{ background: #f1f5f9; }}
    code {{ background: #f1f5f9; padding: 2px 5px; border-radius: 4px; }}
  </style>
</head>
<body>
  <h1>SubMesh Action Brief: {esc(req.business_name)}</h1>
  <div class="meta">
    <strong>Generated At:</strong> {esc(gen_at)} &nbsp;|&nbsp;
    <strong>Mode:</strong> {esc(req.execution_mode.upper())} &nbsp;|&nbsp;
    <strong>Evidence:</strong> {esc(result.evidence_status.upper())}<br />
    <strong>Total Runtime:</strong> {result.total_latency_ms:.0f} ms &nbsp;|&nbsp;
    <strong>Cost:</strong> {esc(result.cost_summary.display_label())}<br />
    <strong>Target Audience:</strong> {esc(req.target_audience)}<br />
    <strong>Stage / Budget:</strong> {esc(req.budget_note)}<br />
    <strong>Live Distinct Subnets:</strong> {esc(live_badges)}
    {(f'<br /><strong>SN64 Model Catalog:</strong> {esc(result.sn64_catalog_summary)}' if result.sn64_catalog_summary else '')}
  </div>
  {ungrounded_html}
  {errors_html}
  {brief_html}
  {arena_html}
  <h2>Live Market Evidence (SN22)</h2>
  <ul>{signals_html or '<li>No live web signals attached.</li>'}</ul>
  <h2>Bittensor Execution Telemetry Ledger</h2>
  <table>
    <thead>
      <tr><th>Step</th><th>Subnet</th><th>Netuid</th><th>Model / Endpoint</th><th>Latency</th><th>Cost</th><th>Path</th><th>Status</th></tr>
    </thead>
    <tbody>{telemetry_rows}</tbody>
  </table>
</body>
</html>"""


def render_pdf_report(result: SubMeshRunResult) -> bytes:
    """Render a clean, Unicode-capable PDF brief with full Arena, personas, and telemetry."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    ttf_pair = _find_unicode_ttf()
    unicode_active = False
    font_family = "Helvetica"
    if ttf_pair:
        reg_path, bold_path = ttf_pair
        pdf.add_font("SubMeshSans", "", reg_path)
        pdf.add_font("SubMeshSans", "B", bold_path or reg_path)
        font_family = "SubMeshSans"
        unicode_active = True

    def _heading(title: str) -> None:
        pdf.set_x(pdf.l_margin)
        pdf.set_font(font_family, "B", 13)
        pdf.set_text_color(16, 21, 31)
        pdf.ln(3)
        pdf.multi_cell(pdf.epw, 7, _pdf_safe(title, unicode_font_active=unicode_active))
        pdf.set_font(font_family, "", 10)
        pdf.set_text_color(30, 41, 59)

    def _body(text: str) -> None:
        pdf.set_x(pdf.l_margin)
        pdf.set_font(font_family, "", 10)
        pdf.multi_cell(pdf.epw, 5.5, _pdf_safe(text, unicode_font_active=unicode_active), wrapmode="CHAR")

    req = result.request
    gen_at = _export_timestamp(result)
    pdf.set_font(font_family, "B", 16)
    pdf.multi_cell(pdf.epw, 9, _pdf_safe(f"SubMesh Brief: {req.business_name}", unicode_font_active=unicode_active))

    live_str = ", ".join(f"SN{n}" for n in result.distinct_live_netuids) or "None"
    sn64_line = f"\nSN64 Model Catalog: {result.sn64_catalog_summary}" if result.sn64_catalog_summary else ""
    _body(
        f"Generated: {gen_at} | Mode: {req.execution_mode.upper()} | Evidence: {result.evidence_status.upper()}\n"
        f"Runtime: {result.total_latency_ms:.0f} ms | Cost: {result.cost_summary.display_label()} | Live Subnets: {live_str}\n"
        f"Audience: {req.target_audience}\nStage: {req.budget_note}{sn64_line}"
    )

    if result.evidence_status == "unavailable" and result.brief:
        _heading("WARNING: UNGROUNDED BRIEF")
        _body("Live SN22 evidence was not used or was unavailable for this run. Verify claims before acting.")

    if result.errors:
        _heading("Execution Errors")
        for err in result.errors:
            _body(f"* {err}")

    if result.brief:
        b = result.brief
        _heading("Executive Summary")
        _body(b.executive_summary)
        _heading("Positioning Statement")
        _body(b.positioning_statement)

        for label, items in [
            ("Target Personas", b.target_personas),
            ("Market Opportunities", b.market_opportunities),
            ("Competitor Gaps", b.competitor_gaps),
            ("Social Launch Posts", b.social_posts),
            ("Ad Angles", b.ad_angles),
            ("7-Day Execution Plan", b.seven_day_plan),
            ("Cited Evidence URLs", b.cited_urls),
            ("Related Verified Sources", b.related_urls),
        ]:
            if items:
                _heading(label)
                for item in items:
                    _body(f"* {item}")

    if result.arena:
        a = result.arena
        _heading("Subnet Arena Comparison")
        p_pts = f"{a.primary_score.total_score}/100" if a.primary_score else "N/A"
        s_pts = f"{a.secondary_score.total_score}/100" if a.secondary_score else "N/A"
        _body(
            f"Recommended: {a.recommended_winner or 'N/A'}\n"
            f"SN{a.primary_netuid} ({a.primary_subnet}): {p_pts} ({a.primary_latency_ms:.0f} ms, {a.primary_status})\n"
            f"{a.primary_output[:700]}\n\n"
            f"SN{a.secondary_netuid} ({a.secondary_subnet}): {s_pts} ({a.secondary_latency_ms:.0f} ms, {a.secondary_status})\n"
            f"{a.secondary_output[:700]}"
        )

    _heading("Live Market Evidence (SN22)")
    if result.signals:
        for sig in result.signals:
            _body(f"[{sig.source.upper()}] {sig.title}: {sig.snippet} ({sig.url})")
    else:
        _body("No live web signals attached.")

    _heading("Bittensor Execution Telemetry")
    for t in result.telemetry:
        cost_str = f"${t.cost_usd:.4f} ({t.cost_status})" if t.cost_usd is not None else t.cost_status
        _body(
            f"* {t.step_name} | SN{t.netuid} {t.subnet_name} | {t.latency_ms:.1f} ms | "
            f"cost={cost_str} | {t.routing_path} | {t.status}"
        )

    return bytes(pdf.output())
