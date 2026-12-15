# SubMesh

[![SubMesh CI](https://github.com/GPOLNFT/submesh/actions/workflows/ci.yml/badge.svg)](https://github.com/GPOLNFT/submesh/actions/workflows/ci.yml)

**One business question in, one source-backed action plan out — researched live, cross-checked across independent Bittensor AIs, never guessed.**

> **Problem & Solution in One Sentence:** Single AI tools often hallucinate outdated strategies with no proof or backup; **SubMesh** pulls live web/social evidence (`SN22`), runs independent Bittensor AIs (`SN4`, `SN118`, `SN64`) side-by-side with automatic failover, and exports a verified brief you can audit.

> Built for the **2026 Bittensor Global Hackathon (HackQuest)** — **Track 3: Build with Bittensor Subnets**

---

## Why SubMesh vs. Centralized AI (Perplexity / ChatGPT)?

| Capability | Centralized AI Wrapper | SubMesh (Track 3 Multi-Subnet Engine) |
| --- | --- | --- |
| **Data Grounding** | Single vendor index / stale weights | Live Web, X & Reddit evidence via **DeSearch (SN22)** with URL & age validation |
| **Evidence Guard** | Hallucinates strategy even when search fails | **Strict Live Evidence Guard**: halts ungrounded synthesis unless explicitly overridden |
| **Inference Resilience** | Single API outage breaks workflow | **Cross-Subnet Failover Router** across **SN4 (Sybil/Targon)**, **SN64 (Chutes)**, **SN118 (HeyDitto)**, **SN19** |
| **Strategy Benchmarking** | One opaque response | **Subnet Arena**: parallel execution across two independent subnets + 5-axis radar scoring |
| **Cost & Provenance** | Black-box pricing | **3-Way Cost Accounting** (`Actual / Estimated / Unknown`) + per-call `netuid` & latency ledger |
| **On-Chain Discovery** | None | Live **Finney JSON-RPC**, **SN64 Catalog**, & **Taostats Gamma Service Explorer** |

---

## How SubMesh Feeds Bittensor Subnet Economics (Track 3 Focus)

While Track 1 projects design miner/validator consensus for a single new subnet, **SubMesh is a Track 3 application-layer demand engine** that strengthens existing subnets:
- **Real Usage & Gamma Demand:** Routes real business workloads to specialized subnets (`SN22` search, `SN4` confidential compute, `SN64` serverless inference, `SN118` memory router), driving actual API volume and Gamma burn.
- **Competitive Quality Selection:** *Subnet Arena* benchmarks independent subnets side-by-side on the same prompt and live evidence, rewarding subnets that deliver fresher, better-grounded, lower-latency responses.
- **Subnet Resilience:** Multi-subnet failover + live Taostats Gamma service discovery decouples end-users from single-subnet downtime or deregistration risk.

---

## Target Users & Commercialization

- **Target Customers:** Lean startup founders, Web3 growth teams, and digital product agencies who need fast, source-backed competitor & go-to-market decisions.
- **Revenue Model:** Freemium workspace (Demo + keyless Finney discovery), Pay-per-brief / Gamma-backed usage credits, and Team SaaS subscriptions with white-label PDF/HTML reporting.

---

## Architecture

```text
User Challenge (Streamlit SaaS Command Center)
        │
        ▼
[1. Live Evidence Stage] ──────► DeSearch / Datura (SN22)
   (Strict P0 Evidence Guard)    (Real-time Web, X & Reddit signals + cost_usd)
        │
        ▼
[2. Multi-Subnet Router] ──────► Primary: Sybil/Targon (SN4) or Chutes (SN64)
   (Timeout / Failover / Arena)  Failover/Arena: SN64, SN118 (HeyDitto), SN19
        │
        ▼
[3. Scoring, Visuals & Export]
   - 5-axis Heuristic Arena Radar & Claim-Evidence Alignment
   - 3-Way Cost Accounting (Actual / Estimated / Unknown)
   - Unicode PDF, Escaped HTML & Markdown Brief Exports
   - Keyless Finney RPC + Taostats Gamma Explorer
```

---

## Quickstart

```bash
git clone https://github.com/GPOLNFT/submesh.git
cd submesh
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Add available keys in .env or Settings & Keys in the UI
streamlit run app.py
```

Keyless **Finney Mainnet RPC**, **SN64 Live Model Catalog**, and **Demo Simulation Mode** work out of the box with zero keys.

---

## Automated Tests & CI

Verified via GitHub Actions (`ubuntu-latest`, Python 3.12) and locally on Python 3.14:
- **18/18 unit tests passing (`pytest -v`)** covering HTTP `401/429/500`, timeouts, `SN64 -> SN19` failover, JSON repair retry, P0 evidence guard, claim-evidence alignment, real date freshness, 3-way cost accounting, SVG/HTML XSS escaping, and Unicode PDF export.

```bash
pytest -v
```

---

## Documentation & Roadmap

- [Project Proposal (Checkpoint #1)](./docs/PROPOSAL.md)
- **Dec 8 – Dec 13, 2026:** Core Python architecture, Multi-Subnet Router, SaaS Command Center UI, 18/18 CI tests.
- **Dec 14 – Dec 22, 2026 (Checkpoint #2):** Live subnet integrations (`Taostats`, `SN4 Sybil`, `SN22`, `SN64`, `SN118`), Arena radar scoring, Unicode PDF exports.
- **Dec 23 – Jan 12, 2027 (Final Submission):** Live end-to-end demo verification, 2–3 minute walkthrough video, pitch summary, final HackQuest submission.

---

## License

MIT
