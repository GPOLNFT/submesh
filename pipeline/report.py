"""Exportable Markdown and HTML briefing report generators for SubMesh."""

from __future__ import annotations

import html
from pipeline.schemas import SubMeshRunResult


def render_markdown_report(result: SubMeshRunResult) -> str:
    """Render a clean, portable Markdown campaign report with subnet provenance."""
    req = result.request
    b = result.brief

    lines: list[str] = [
        f"# SubMesh Campaign Brief — {req.business_name}",
        "",
        f"- **Target Audience:** {req.target_audience}",
        f"- **Budget / Stage:** {req.budget_note}",
        f"- **Total Runtime:** {result.total_latency_ms:.0f} ms",
        f"- **Live Distinct Subnets Used:** {', '.join(f'SN{n}' for n in result.distinct_live_netuids) or 'Demo Simulation Mode'}",
        "",
        "## Executive Summary",
        b.executive_summary,
        "",
        "## Positioning Statement",
        f"> {b.positioning_statement}",
        "",
        "## Market Opportunities",
        *[f"- {item}" for item in b.market_opportunities],
        "",
        "## Competitor Gaps",
        *[f"- {item}" for item in b.competitor_gaps],
        "",
        "## Social Media Launch Posts",
        *[f"1. {post}" for post in b.social_posts],
        "",
        "## Ad Angles",
        *[f"- {angle}" for angle in b.ad_angles],
        "",
        "## 7-Day Execution Plan",
        *[f"- {day}" for day in b.seven_day_plan],
        "",
        "## Live Market Signals (SN22 — DeSearch)",
    ]

    for sig in result.signals:
        link_part = f" ([source]({sig.url}))" if sig.url else ""
        lines.append(f"- **[{sig.source.upper()}] {sig.title}**{link_part}: {sig.snippet}")

    lines.extend(
        [
            "",
            "## Bittensor Execution Telemetry Ledger",
            "| Step | Subnet | Netuid | Model / Endpoint | Latency (ms) | Path | Status |",
            "| --- | --- | --- | --- | ---: | --- | --- |",
        ]
    )
    for t in result.telemetry:
        lines.append(
            f"| {t.step_name} | {t.subnet_name} | SN{t.netuid} | `{t.model_or_endpoint}` | "
            f"{t.latency_ms:.1f} | {t.routing_path} | {t.status} |"
        )

    return "\n".join(lines)


def render_html_report(result: SubMeshRunResult) -> str:
    """Render a standalone, print-friendly HTML campaign brief."""
    esc = html.escape
    req = result.request
    b = result.brief

    def _li(items: list[str]) -> str:
        return "".join(f"<li>{esc(item)}</li>" for item in items)

    telemetry_rows = "".join(
        "<tr>"
        f"<td>{esc(t.step_name)}</td>"
        f"<td>{esc(t.subnet_name)}</td>"
        f"<td><strong>SN{t.netuid}</strong></td>"
        f"<td><code>{esc(t.model_or_endpoint)}</code></td>"
        f"<td>{t.latency_ms:.1f} ms</td>"
        f"<td>{esc(t.routing_path)}</td>"
        f"<td>{esc(t.status)}</td>"
        "</tr>"
        for t in result.telemetry
    )

    signals_html = "".join(
        f"<li><strong>[{esc(s.source.upper())}] {esc(s.title)}</strong>: {esc(s.snippet)}</li>"
        for s in result.signals
    )

    live_badges = (
        ", ".join(f"SN{n}" for n in result.distinct_live_netuids)
        if result.distinct_live_netuids
        else "Demo Simulation Mode"
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>SubMesh Brief — {esc(req.business_name)}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; max-width: 920px; margin: 40px auto; padding: 0 20px; color: #0f172a; line-height: 1.6; }}
    h1 {{ border-bottom: 2px solid #0ea5e9; padding-bottom: 8px; }}
    h2 {{ margin-top: 28px; color: #0369a1; }}
    .meta {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px 18px; margin-bottom: 24px; }}
    blockquote {{ border-left: 4px solid #0ea5e9; margin: 12px 0; padding: 8px 16px; background: #f0f9ff; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 14px; }}
    th, td {{ border: 1px solid #cbd5e1; padding: 8px 10px; text-align: left; }}
    th {{ background: #f1f5f9; }}
    code {{ background: #f1f5f9; padding: 2px 5px; border-radius: 4px; }}
  </style>
</head>
<body>
  <h1>SubMesh Campaign Brief: {esc(req.business_name)}</h1>
  <div class="meta">
    <strong>Target Audience:</strong> {esc(req.target_audience)}<br />
    <strong>Stage / Budget:</strong> {esc(req.budget_note)}<br />
    <strong>Total Runtime:</strong> {result.total_latency_ms:.0f} ms<br />
    <strong>Live Distinct Subnets:</strong> {esc(live_badges)}
  </div>

  <h2>Executive Summary</h2>
  <p>{esc(b.executive_summary)}</p>

  <h2>Positioning Statement</h2>
  <blockquote>{esc(b.positioning_statement)}</blockquote>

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

  <h2>Live Market Signals (SN22 — DeSearch)</h2>
  <ul>{signals_html}</ul>

  <h2>Bittensor Execution Telemetry Ledger</h2>
  <table>
    <thead>
      <tr><th>Step</th><th>Subnet</th><th>Netuid</th><th>Model / Endpoint</th><th>Latency</th><th>Path</th><th>Status</th></tr>
    </thead>
    <tbody>{telemetry_rows}</tbody>
  </table>
</body>
</html>"""
