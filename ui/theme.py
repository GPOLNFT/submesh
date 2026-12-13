"""Obsidian/Navy/Cyan SaaS design system CSS for SubMesh."""

from __future__ import annotations

import streamlit as st

SAAS_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}
code, pre, .mono {
    font-family: 'JetBrains Mono', monospace !important;
}
#MainMenu, header[data-testid="stHeader"], footer, div[data-testid="stToolbar"] {
    display: none !important;
}
.block-container {
    padding-top: 1.5rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1280px !important;
}
.stApp {
    background:
        radial-gradient(circle at 14% 6%, rgba(37, 217, 206, 0.08), transparent 30%),
        radial-gradient(circle at 86% 10%, rgba(152, 117, 245, 0.10), transparent 32%),
        #10151F;
    color: #F1F5F9;
}

/* Sidebar SaaS Rail */
section[data-testid="stSidebar"] {
    background: #0B1019 !important;
    border-right: 1px solid rgba(148, 163, 184, 0.12) !important;
}
section[data-testid="stSidebar"] .stRadio > div[role="radiogroup"] {
    gap: 6px;
}
section[data-testid="stSidebar"] .stRadio > div[role="radiogroup"] label {
    background: rgba(23, 36, 52, 0.45);
    border: 1px solid rgba(148, 163, 184, 0.10);
    border-radius: 10px;
    padding: 9px 12px;
    margin: 0;
    transition: all 0.18s ease;
}
section[data-testid="stSidebar"] .stRadio > div[role="radiogroup"] label:hover {
    border-color: rgba(37, 217, 206, 0.45);
    background: rgba(23, 36, 52, 0.85);
}

/* Inputs & Buttons */
.stTextInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"] > div {
    background: #141C2B !important;
    border: 1px solid rgba(148, 163, 184, 0.20) !important;
    border-radius: 10px !important;
    color: #F8FAFC !important;
}
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
    border-radius: 10px !important;
    font-weight: 600 !important;
    transition: transform 0.12s ease, box-shadow 0.18s ease !important;
}
.stFormSubmitButton > button[kind="primary"], .stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #25D9CE 0%, #6366F1 55%, #9875F5 100%) !important;
    border: none !important;
    color: #071018 !important;
    box-shadow: 0 6px 20px rgba(37, 217, 206, 0.22);
}
.stFormSubmitButton > button[kind="primary"]:hover, .stButton > button[kind="primary"]:hover {
    transform: translateY(-1px);
    box-shadow: 0 10px 26px rgba(37, 217, 206, 0.34);
}

/* Cards & Grids */
.sm-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
    background: linear-gradient(135deg, #172434 0%, #121A28 100%);
    border: 1px solid rgba(37, 217, 206, 0.22);
    border-radius: 16px;
    padding: 20px 24px;
    margin-bottom: 18px;
}
.sm-header h1 {
    margin: 4px 0 4px 0;
    font-size: 1.65rem;
    font-weight: 700;
    color: #F8FAFC;
    letter-spacing: -0.02em;
}
.sm-header p {
    margin: 0;
    color: #94A3B8;
    font-size: 0.92rem;
}
.sm-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 11px;
    border-radius: 999px;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
}
.sm-pill-cyan { color: #25D9CE; background: rgba(37, 217, 206, 0.10); border: 1px solid rgba(37, 217, 206, 0.35); }
.sm-pill-violet { color: #C4B5FD; background: rgba(152, 117, 245, 0.12); border: 1px solid rgba(152, 117, 245, 0.35); }
.sm-pill-amber { color: #FBBF24; background: rgba(245, 158, 11, 0.12); border: 1px solid rgba(245, 158, 11, 0.35); }
.sm-pill-rose { color: #FB7185; background: rgba(244, 63, 94, 0.12); border: 1px solid rgba(244, 63, 94, 0.35); }
.sm-pill-slate { color: #94A3B8; background: rgba(148, 163, 184, 0.10); border: 1px solid rgba(148, 163, 184, 0.25); }

.kpi-card {
    background: #172434;
    border: 1px solid rgba(148, 163, 184, 0.16);
    border-radius: 14px;
    padding: 15px 18px;
}
.kpi-label {
    color: #94A3B8;
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    font-weight: 600;
}
.kpi-value {
    color: #F8FAFC;
    font-size: 1.5rem;
    font-weight: 700;
    margin-top: 6px;
    font-family: 'JetBrains Mono', monospace;
}
.kpi-sub {
    color: #25D9CE;
    font-size: 0.78rem;
    margin-top: 4px;
}

.sm-panel {
    background: #141C2B;
    border: 1px solid rgba(148, 163, 184, 0.16);
    border-radius: 14px;
    padding: 18px 20px;
    margin-bottom: 14px;
}
.sm-grid-2 {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
    gap: 14px;
}
.ev-card {
    background: #172434;
    border: 1px solid rgba(148, 163, 184, 0.15);
    border-radius: 12px;
    padding: 14px 16px;
}
.ev-title {
    color: #F8FAFC;
    font-weight: 600;
    font-size: 0.94rem;
    margin: 8px 0 6px 0;
}
.ev-snippet {
    color: #CBD5E1;
    font-size: 0.85rem;
    line-height: 1.5;
}
.ev-meta {
    margin-top: 10px;
    font-size: 0.76rem;
    color: #94A3B8;
    display: flex;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
}
.ev-meta a { color: #25D9CE; text-decoration: none; }
.ev-meta a:hover { text-decoration: underline; }

/* Animated SVG flow */
@keyframes dashFlow {
    to { stroke-dashoffset: -28; }
}
.flow-anim {
    stroke-dasharray: 8 6;
    animation: dashFlow 1.4s linear infinite;
}

/* Styled Telemetry Table */
.sm-table-wrap {
    overflow-x: auto;
    border-radius: 12px;
    border: 1px solid rgba(148, 163, 184, 0.16);
    background: #141C2B;
}
.sm-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.84rem;
}
.sm-table th {
    background: #172434;
    color: #94A3B8;
    font-size: 0.74rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    padding: 11px 14px;
    text-align: left;
    border-bottom: 1px solid rgba(148, 163, 184, 0.16);
}
.sm-table td {
    padding: 10px 14px;
    color: #E2E8F0;
    border-bottom: 1px solid rgba(148, 163, 184, 0.08);
}
.sm-table tr:last-child td { border-bottom: none; }

/* Arena Score Bars */
.bar-track {
    width: 100%;
    height: 8px;
    background: #0B1019;
    border-radius: 999px;
    overflow: hidden;
    margin: 4px 0 10px 0;
}
.bar-fill-a { height: 100%; background: linear-gradient(90deg, #25D9CE, #38BDF8); border-radius: 999px; }
.bar-fill-b { height: 100%; background: linear-gradient(90deg, #9875F5, #C084FC); border-radius: 999px; }

.health-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 7px 10px;
    margin-bottom: 6px;
    border-radius: 8px;
    background: rgba(23, 36, 52, 0.65);
    border: 1px solid rgba(148, 163, 184, 0.12);
    font-size: 0.80rem;
}
</style>
"""


def inject_theme() -> None:
    """Inject SubMesh SaaS CSS into the Streamlit page."""
    st.markdown(SAAS_CSS, unsafe_allow_html=True)
