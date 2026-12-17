"""Executive Obsidian SaaS design system CSS for SubMesh (NeuralFlow / NeoSignal / n8n inspired)."""

from __future__ import annotations

import streamlit as st

SAAS_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root {
    --bg-root: #090C12;
    --bg-sidebar: #0D1119;
    --bg-surface: #111722;
    --bg-elevated: #161E2E;
    --border-subtle: rgba(255, 255, 255, 0.08);
    --border-strong: rgba(255, 255, 255, 0.16);
    --accent-cyan: #2DD4BF;
    --accent-violet: #818CF8;
    --accent-amber: #F59E0B;
    --accent-rose: #FB7185;
    --text-primary: #F8FAFC;
    --text-secondary: #94A3B8;
}

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    color: var(--text-primary);
}
code, pre, .mono {
    font-family: 'JetBrains Mono', monospace !important;
}

/* Hide default Streamlit chrome */
#MainMenu, header[data-testid="stHeader"], footer, div[data-testid="stToolbar"], div[data-testid="stDecoration"] {
    display: none !important;
}
.block-container {
    padding-top: 1.6rem !important;
    padding-bottom: 3rem !important;
    max-width: 1320px !important;
}
.stApp {
    background:
        radial-gradient(circle at 15% 0%, rgba(45, 212, 191, 0.055), transparent 38%),
        radial-gradient(circle at 88% 4%, rgba(129, 140, 248, 0.065), transparent 36%),
        var(--bg-root) !important;
    color: var(--text-primary) !important;
}

/* Typography Hierarchy */
h1, h2, h3, h4 {
    color: var(--text-primary) !important;
    letter-spacing: -0.02em !important;
}
p, li, span, label {
    font-size: 0.92rem;
}

/* Sidebar SaaS Rail */
section[data-testid="stSidebar"] {
    background: var(--bg-sidebar) !important;
    border-right: 1px solid var(--border-subtle) !important;
    min-width: 268px !important;
}
section[data-testid="stSidebar"] .stRadio > div[role="radiogroup"] {
    gap: 5px;
}
section[data-testid="stSidebar"] .stRadio > div[role="radiogroup"] label {
    background: transparent !important;
    border: 1px solid transparent !important;
    border-radius: 10px !important;
    padding: 9px 12px !important;
    margin: 0 !important;
    color: #CBD5E1 !important;
    font-weight: 500 !important;
    transition: all 0.15s ease;
}
section[data-testid="stSidebar"] .stRadio > div[role="radiogroup"] label:hover {
    background: rgba(255, 255, 255, 0.04) !important;
    border-color: var(--border-subtle) !important;
    color: #FFFFFF !important;
}
section[data-testid="stSidebar"] .stRadio > div[role="radiogroup"] label:has(input:checked) {
    background: rgba(45, 212, 191, 0.10) !important;
    border-color: rgba(45, 212, 191, 0.35) !important;
    color: #2DD4BF !important;
    font-weight: 600 !important;
}

/* Forms & Containers */
div[data-testid="stForm"] {
    background: var(--bg-surface) !important;
    border: 1px solid var(--border-strong) !important;
    border-radius: 16px !important;
    padding: 22px 24px !important;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
}

/* Inputs, Textareas, Selectboxes & Popovers — High Contrast */
.stTextInput label, .stTextArea label, .stSelectbox label, .stSlider label, .stRadio > label {
    color: #CBD5E1 !important;
    font-size: 0.82rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.01em !important;
    margin-bottom: 4px !important;
}
.stTextInput input, .stTextArea textarea {
    background: #0B0F17 !important;
    border: 1px solid rgba(148, 163, 184, 0.28) !important;
    border-radius: 10px !important;
    color: #F8FAFC !important;
    font-size: 0.92rem !important;
    padding: 10px 12px !important;
}
.stTextInput input:focus, .stTextArea textarea:focus {
    border-color: var(--accent-cyan) !important;
    box-shadow: 0 0 0 2px rgba(45, 212, 191, 0.18) !important;
}

/* Selectbox & Dropdown Menu Popover Visibility */
.stSelectbox div[data-baseweb="select"] > div {
    background: #0B0F17 !important;
    border: 1px solid rgba(148, 163, 184, 0.32) !important;
    border-radius: 10px !important;
    color: #F8FAFC !important;
}
.stSelectbox div[data-baseweb="select"] svg {
    fill: #CBD5E1 !important;
}
div[data-baseweb="popover"], div[data-baseweb="menu"], ul[role="listbox"] {
    background: #161E2E !important;
    border: 1px solid rgba(148, 163, 184, 0.32) !important;
    border-radius: 10px !important;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.65) !important;
}
li[role="option"] {
    background: #161E2E !important;
    color: #F1F5F9 !important;
    font-size: 0.9rem !important;
}
li[role="option"]:hover, li[role="option"][aria-selected="true"] {
    background: rgba(45, 212, 191, 0.16) !important;
    color: #2DD4BF !important;
}

/* Checkboxes & Radios — Crisp Visible Borders on Dark Screen */
div[data-testid="stCheckbox"] {
    background: rgba(255, 255, 255, 0.025);
    border: 1px solid rgba(148, 163, 184, 0.22);
    border-radius: 10px;
    padding: 9px 12px;
    margin-top: 4px;
}
div[data-testid="stCheckbox"]:hover {
    border-color: rgba(45, 212, 191, 0.45);
}
div[data-testid="stCheckbox"] label span, div[data-testid="stRadio"] label span {
    color: #F1F5F9 !important;
    font-weight: 500 !important;
}
div[data-testid="stCheckbox"] span[role="checkbox"],
label[data-baseweb="checkbox"] > span:first-child {
    border: 2px solid #94A3B8 !important;
    background-color: #0B0F17 !important;
    border-radius: 5px !important;
}
label[data-baseweb="checkbox"]:has(input:checked) > span:first-child {
    border-color: #2DD4BF !important;
    background-color: #2DD4BF !important;
}
label[data-baseweb="radio"] > div:first-child {
    border-color: #94A3B8 !important;
    background-color: #0B0F17 !important;
}
label[data-baseweb="radio"]:has(input:checked) > div:first-child {
    border-color: #2DD4BF !important;
}

/* Highlighted Allow Evidence-Free Warning Box */
.allow-guard-box {
    background: rgba(245, 158, 11, 0.08);
    border: 1px solid rgba(245, 158, 11, 0.42);
    border-left: 4px solid #F59E0B;
    border-radius: 10px;
    padding: 10px 14px 4px 14px;
    margin: 6px 0 12px 0;
}
.allow-guard-title {
    color: #FBBF24;
    font-size: 0.78rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    margin-bottom: 2px;
}

/* Primary Buttons */
.stButton > button, .stFormSubmitButton > button {
    border-radius: 10px !important;
    font-weight: 600 !important;
    font-size: 0.92rem !important;
    padding: 0.58rem 1.1rem !important;
    border: 1px solid var(--border-strong) !important;
    background: var(--bg-elevated) !important;
    color: #F8FAFC !important;
    transition: all 0.16s ease !important;
}
.stButton > button:hover {
    border-color: rgba(45, 212, 191, 0.5) !important;
    background: #1C263B !important;
}
.stFormSubmitButton > button[kind="primary"], .stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #2DD4BF 0%, #38BDF8 50%, #818CF8 100%) !important;
    border: none !important;
    color: #061017 !important;
    font-weight: 700 !important;
    box-shadow: 0 6px 22px rgba(45, 212, 191, 0.22);
}
.stFormSubmitButton > button[kind="primary"]:hover, .stButton > button[kind="primary"]:hover {
    transform: translateY(-1px);
    box-shadow: 0 10px 28px rgba(45, 212, 191, 0.34);
}

/* Colored Export Download Buttons (PDF = Cyan/Teal, HTML = Violet, Markdown = Emerald) */
div[data-testid="stHorizontalBlock"]:has(.stDownloadButton) div[data-testid="stColumn"]:nth-child(1) .stDownloadButton > button,
div[data-testid="stHorizontalBlock"]:has(.stDownloadButton) div[data-testid="column"]:nth-child(1) .stDownloadButton > button {
    background: linear-gradient(135deg, rgba(14, 165, 233, 0.24), rgba(45, 212, 191, 0.18)) !important;
    border: 1px solid rgba(45, 212, 191, 0.55) !important;
    color: #5EEAD4 !important;
}
div[data-testid="stHorizontalBlock"]:has(.stDownloadButton) div[data-testid="stColumn"]:nth-child(1) .stDownloadButton > button:hover,
div[data-testid="stHorizontalBlock"]:has(.stDownloadButton) div[data-testid="column"]:nth-child(1) .stDownloadButton > button:hover {
    background: linear-gradient(135deg, rgba(14, 165, 233, 0.40), rgba(45, 212, 191, 0.30)) !important;
    color: #FFFFFF !important;
}
div[data-testid="stHorizontalBlock"]:has(.stDownloadButton) div[data-testid="stColumn"]:nth-child(2) .stDownloadButton > button,
div[data-testid="stHorizontalBlock"]:has(.stDownloadButton) div[data-testid="column"]:nth-child(2) .stDownloadButton > button {
    background: linear-gradient(135deg, rgba(129, 140, 248, 0.24), rgba(168, 85, 247, 0.18)) !important;
    border: 1px solid rgba(129, 140, 248, 0.55) !important;
    color: #C7D2FE !important;
}
div[data-testid="stHorizontalBlock"]:has(.stDownloadButton) div[data-testid="stColumn"]:nth-child(2) .stDownloadButton > button:hover,
div[data-testid="stHorizontalBlock"]:has(.stDownloadButton) div[data-testid="column"]:nth-child(2) .stDownloadButton > button:hover {
    background: linear-gradient(135deg, rgba(129, 140, 248, 0.40), rgba(168, 85, 247, 0.30)) !important;
    color: #FFFFFF !important;
}
div[data-testid="stHorizontalBlock"]:has(.stDownloadButton) div[data-testid="stColumn"]:nth-child(3) .stDownloadButton > button,
div[data-testid="stHorizontalBlock"]:has(.stDownloadButton) div[data-testid="column"]:nth-child(3) .stDownloadButton > button {
    background: linear-gradient(135deg, rgba(16, 185, 129, 0.24), rgba(20, 184, 166, 0.18)) !important;
    border: 1px solid rgba(52, 211, 153, 0.55) !important;
    color: #6EE7B7 !important;
}
div[data-testid="stHorizontalBlock"]:has(.stDownloadButton) div[data-testid="stColumn"]:nth-child(3) .stDownloadButton > button:hover,
div[data-testid="stHorizontalBlock"]:has(.stDownloadButton) div[data-testid="column"]:nth-child(3) .stDownloadButton > button:hover {
    background: linear-gradient(135deg, rgba(16, 185, 129, 0.40), rgba(20, 184, 166, 0.30)) !important;
    color: #FFFFFF !important;
}
.stDownloadButton > button {
    border-radius: 10px !important;
    font-weight: 600 !important;
    font-size: 0.88rem !important;
    padding: 0.55rem 0.9rem !important;
}

/* Header, KPI Cards, Panels & Dot-Grid Canvas */
.sm-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 14px;
    background: linear-gradient(180deg, #141B29 0%, #101622 100%);
    border: 1px solid var(--border-subtle);
    border-radius: 16px;
    padding: 20px 24px;
    margin-bottom: 16px;
}
.sm-header h1 {
    margin: 6px 0 4px 0;
    font-size: 1.7rem;
    font-weight: 700;
    color: #F8FAFC;
    letter-spacing: -0.025em;
}
.sm-header p {
    margin: 0;
    color: #94A3B8;
    font-size: 0.92rem;
}
.sm-pill {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 0.70rem;
    font-weight: 600;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    white-space: nowrap;
}
.sm-pill-cyan { color: #2DD4BF; background: rgba(45, 212, 191, 0.10); border: 1px solid rgba(45, 212, 191, 0.32); }
.sm-pill-violet { color: #C7D2FE; background: rgba(129, 140, 248, 0.12); border: 1px solid rgba(129, 140, 248, 0.32); }
.sm-pill-amber { color: #FBBF24; background: rgba(245, 158, 11, 0.12); border: 1px solid rgba(245, 158, 11, 0.35); }
.sm-pill-rose { color: #FB7185; background: rgba(244, 63, 94, 0.12); border: 1px solid rgba(244, 63, 94, 0.35); }
.sm-pill-slate { color: #94A3B8; background: rgba(148, 163, 184, 0.10); border: 1px solid rgba(148, 163, 184, 0.24); }

.sm-kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: 14px;
}
@media (max-width: 960px) {
    .sm-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 540px) {
    .sm-kpi-grid { grid-template-columns: 1fr; }
}
.kpi-card {
    background: var(--bg-surface);
    border: 1px solid var(--border-subtle);
    border-radius: 14px;
    padding: 15px 16px;
    min-height: 108px;
    height: 100%;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
}
.kpi-label {
    color: #94A3B8;
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    font-weight: 600;
}
.kpi-value {
    color: #F8FAFC;
    font-size: 1.28rem;
    line-height: 1.25;
    font-weight: 700;
    margin-top: 6px;
    font-family: 'JetBrains Mono', monospace;
    letter-spacing: -0.02em;
}
.kpi-sub {
    color: #2DD4BF;
    font-size: 0.78rem;
    margin-top: 4px;
}

.sm-panel {
    background: var(--bg-surface);
    border: 1px solid var(--border-subtle);
    border-radius: 14px;
    padding: 18px 22px;
    margin-bottom: 14px;
}
.sm-canvas {
    background-color: #0D121C;
    background-image: radial-gradient(rgba(148, 163, 184, 0.14) 1px, transparent 1px);
    background-size: 18px 18px;
    border: 1px solid var(--border-strong);
    border-radius: 14px;
    padding: 16px 20px;
    margin: 12px 0 16px 0;
}
.sm-grid-2 {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
    gap: 14px;
}
.ev-card {
    background: var(--bg-surface);
    border: 1px solid var(--border-subtle);
    border-radius: 12px;
    padding: 16px 18px;
}
.ev-title {
    color: #F8FAFC;
    font-weight: 600;
    font-size: 0.96rem;
    margin: 8px 0 6px 0;
}
.ev-snippet {
    color: #CBD5E1;
    font-size: 0.86rem;
    line-height: 1.55;
}
.ev-meta {
    margin-top: 12px;
    font-size: 0.77rem;
    color: #94A3B8;
    display: flex;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
}
.ev-meta a { color: #2DD4BF; text-decoration: none; font-weight: 600; }
.ev-meta a:hover { text-decoration: underline; }

@keyframes dashFlow {
    to { stroke-dashoffset: -28; }
}
.flow-anim {
    stroke-dasharray: 8 6;
    animation: dashFlow 1.4s linear infinite;
}

.sm-table-wrap {
    overflow-x: auto;
    border-radius: 12px;
    border: 1px solid var(--border-subtle);
    background: var(--bg-surface);
}
.sm-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.80rem;
    table-layout: auto;
}
.sm-table th {
    background: #141C2B;
    color: #94A3B8;
    font-size: 0.70rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    padding: 10px 12px;
    text-align: left;
    border-bottom: 1px solid var(--border-subtle);
    white-space: nowrap;
}
.sm-table td {
    padding: 10px 12px;
    color: #E2E8F0;
    border-bottom: 1px solid rgba(255, 255, 255, 0.05);
    word-break: normal;
    overflow-wrap: break-word;
    vertical-align: top;
}
.sm-table tr:last-child td { border-bottom: none; }

.bar-track {
    width: 100%;
    height: 8px;
    background: #090C12;
    border-radius: 999px;
    overflow: hidden;
    margin: 4px 0 10px 0;
}
.bar-fill-a { height: 100%; background: linear-gradient(90deg, #2DD4BF, #38BDF8); border-radius: 999px; }
.bar-fill-b { height: 100%; background: linear-gradient(90deg, #818CF8, #C084FC); border-radius: 999px; }

.health-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 10px;
    margin-bottom: 6px;
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.025);
    border: 1px solid var(--border-subtle);
    font-size: 0.79rem;
}
.guide-card {
    background: var(--bg-surface);
    border: 1px solid var(--border-subtle);
    border-radius: 14px;
    padding: 18px 20px;
    height: 100%;
}
.guide-step {
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    font-weight: 700;
    color: #2DD4BF;
    background: rgba(45, 212, 191, 0.10);
    border: 1px solid rgba(45, 212, 191, 0.30);
    border-radius: 6px;
    padding: 2px 8px;
    margin-bottom: 8px;
}
</style>
"""


def inject_theme() -> None:
    """Inject SubMesh executive SaaS CSS into the Streamlit page."""
    st.markdown(SAAS_CSS, unsafe_allow_html=True)
