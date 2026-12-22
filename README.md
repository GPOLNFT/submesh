# SubMesh

[![SubMesh CI](https://github.com/GPOLNFT/submesh/actions/workflows/ci.yml/badge.svg)](https://github.com/GPOLNFT/submesh/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-teal.svg)](./LICENSE)

**Ask one business question and get a launch plan backed by verified market links, two competing Bittensor AIs, and automatic backup routing.**

Single AI chats guess answers from memory, invent dead links, and stall when one provider slows down. **SubMesh** turns one business prompt into a source-backed action plan for startup founders, product teams, and lean agencies:

- **Real Market Proof First:** Pulls live web and community signals (`SN22` DeSearch when funded, or `$0.00` HTTP-200 verified HN and GitHub search) before AI writes a word.
- **Two Independent Bittensor AIs:** Sends the same brief to **SN4 (Sybil Hub)** and **SN118 (HeyDitto)** in parallel, scores both strategies side-by-side, and switches automatically across configured routes (`SN4 -> SN118` live; `SN64`/`SN19` LLM failover when keys are configured).
- **Zero-Key Judge Preview:** Open the live app and click **Load Live Grounded Showcase** for an instant verified run with zero API setup, or run live queries with configured keys and export **PDF**, **HTML**, or **Markdown** briefs.

Built for the **2026 Bittensor Global Hackathon (HackQuest)**, **Track 3: Build with Bittensor Subnets**.

- **Try It Live:** [submesh-bittensor.streamlit.app](https://submesh-bittensor.streamlit.app/) (Click **Load Live Grounded Showcase** first for instant zero-quota preview)
- **Walkthrough & Pitch Videos:** [Grounded Demo (1m 58s)](https://assets.hackquest.io/hackathons/projects/demoVideo/tDqayIL-2tnLHQJW4zRp7.mp4) | [Executive Pitch (1m 22s)](docs/demo/submesh_pitch.mp4)
- **HackQuest Project Page:** [hackquest.io/projects/SubMesh](https://www.hackquest.io/projects/SubMesh)

---

## Command Center Preview

| Intelligence Studio & KPI Row | Live Execution Graph & Brief |
| --- | --- |
| ![SubMesh Intelligence Studio](docs/screenshots/studio-overview.png) | ![SubMesh Execution Graph](docs/screenshots/execution-graph.png) |

| Verified Evidence Library (6 Fresh Commercial & OSS URLs) | 5-Axis Subnet Arena (SN4 85.3 vs SN118 66.9) |
| --- | --- |
| ![SubMesh Evidence Library](docs/screenshots/evidence-library.png) | ![SubMesh Subnet Arena](docs/screenshots/subnet-arena.png) |

| Live Bittensor Network & Health (SN4, SN19, SN64, SN118) | |
| --- | --- |
| ![SubMesh Network Health](docs/screenshots/network-health.png) | |

---

## Live Bittensor Verification (Dec 22, 2026)

SubMesh separates offline previews, ungrounded reasoning, and live verified execution explicitly, distinguishing AI inference subnets from chain verification anchors:

| Component / Subnet | Role in SubMesh | Live Status Observed | Verification Method |
| --- | --- | --- | --- |
| **SN4 (Sybil Hub / Targon)** | Primary AI inference & Arena contender | HTTP 200 OK (`deepseek-ai/DeepSeek-V4.1-Flash-1017`, `unbilled: True`) | Live UI ping + grounded showcase (`netuid=4`) |
| **SN118 (HeyDitto)** | Secondary AI inference, Arena contender, & visuals | HTTP 200 OK (`deepseek/deepseek-v4.1-flash-1214`, `$0.0002` measured total, 3 unknown calls) | Live UI ping + grounded showcase (`netuid=118`) |
| **SN19 (Blockmachine Free RPC / Nineteen LLM)** | Live chain anchor (free keyless RPC tier); optional LLM failover | HTTP 200 OK (`rpc.blockmachine.io` chain anchor `#9,779,481`, `$0.00` keyless; sidebar `FREE RPC`; LLM inference requires `NINETEEN_API_KEY`) | Tracked in separate `chain_anchor` field |
| **SN64 (Chutes)** | Serverless open-weight catalog & sequential failover | HTTP 200 OK (25 live models + token pricing via `/v1/models`; inference requires credit) | Keyless live catalog + token-rate cost estimator |
| **SN22 (DeSearch / Datura) + Public Web Fallback** | Live market proof (`SN22` when funded; `$0.00` cached HN + GitHub fallback <= 540 days old, anecdote domains excluded) | `SN22` balance `$0.00` + 6 fresh HTTP-200 topic-verified URLs tagged as `COMMERCIAL`, `OSS REPO`, or `COMMUNITY` | Strict P0 Evidence Guard + live link verification |
| **Taostats Gamma API** | On-chain Gamma spend analytics & published service URLs | HTTP 200 OK (live Gamma spend analytics + published service URLs table) | Live query to `/v1/gamma/services` & `/v1/gamma/service-urls` |
| **Bittensor Finney RPC** | Live chain state verification (keyless) | Connected to Bittensor Finney public RPC (`50` peers) | Public Finney JSON-RPC |

> Legacy note: SN18 Corcel (`api.corcel.io`) failed DNS resolution during verification and was removed from the active subnet registry (`SUBNET_REGISTRY`), isolated only as a legacy fallback spec. Active multimodal visual generation uses **SN118 (HeyDitto)**.

---

## Architecture & Multi-Subnet Flow

```mermaid
flowchart LR
    U[User Business Question] --> G{Mode & SN22 Guard}
    G -->|Live Full| SN22[SN22 DeSearch: Web, X & Reddit Proof]
    G -->|No Key / Override| S2[Multi-Subnet Router]
    SN22 -->|Verified Signals + Cost| S2
    S2 -->|Primary| SN4[SN4 Sybil Hub]
    S2 -->|Multi-Hop Fallback| SN64[SN64 Chutes / SN19 Nineteen]
    S2 -->|Parallel Arena| SN118[SN118 HeyDitto Reasoning & Visuals]
    SN4 --> AR[5-Axis Heuristic Arena + Claim Alignment]
    SN118 --> AR
    AR --> R[3-Way Cost Ledger + PDF / HTML / Markdown Exports]
    TS[Keyless Finney RPC & Taostats Gamma URLs] --> NH[Network & Health Diagnostics]
```

### Core Engineering Guarantees

1. **P0 Strict Live Evidence Guard:** If live `SN22` web evidence is requested and unavailable, synthesis stops before inventing claims unless you explicitly opt in to an ungrounded run (which stamps `UNGROUNDED` clearly across the UI and PDF/HTML/Markdown exports).
2. **Multi-Hop Failover & Honest Arena:** `MultiSubnetRouter` cascades across configured subnets (`SN4 -> SN118 -> SN64 -> SN19`) on timeout or HTTP error. In Live mode, **Subnet Arena** activates automatically only when at least 2 inference keys are configured, scoring distinct subnets using a 5-axis heuristic rubric (Evidence Support 30, Problem Solving 25, Actionability 20, Audience Fit 15, Originality 10).
3. **3-Way Cost Accounting:** Every execution call is tracked explicitly as `actual` (reported by the provider, such as HeyDitto `usage.cost` or DeSearch metadata), `estimated` (calculated from live token counts multiplied by Chutes `/v1/models` per-million pricing), or `unknown` when a provider returns no billing data.
4. **Export Completeness & Output Safety:** All LLM text and URLs are escaped with `html.escape()` and scheme-validated before rendering SVG graphs, HTML briefs, or Unicode PDF reports. Exports include target personas, cited source URLs, Arena scores, and UTC timestamps.

---

## Why Bittensor Subnets & Competitive Advantage

Centralized chatbots lock you into one provider, hide sources when search fails, and stop when a single API slows down. SubMesh turns Bittensor's specialized subnet ecosystem into one coherent decision workflow:

| Alternative | Live Market Proof | Second Opinion | Outage / Paywall Backup | Cost Audit Trail |
| --- | --- | --- | --- | --- |
| **Single AI Chat (ChatGPT / Claude)** | Model-dependent, often stale | Single model guess | Breaks if vendor stalls | Flat monthly black box |
| **Search Wrappers (Perplexity)** | Web links only | Single synthesis pass | No cross-provider failover | Opaque per-query cost |
| **SubMesh (Track 3 Multi-Subnet)** | `SN22` DeSearch + Strict 402 Guard | `SN4` vs `SN118` Arena Scoring (with 1.5-pt Near-Tie Guard) | Multi-hop `SN4 -> SN118 -> SN64 -> SN19` | `Actual / Estimated / Unknown` per step |

### Single-LLM Baseline vs SubMesh (3 Live Scenarios, `data/single_llm_baseline.json`)

Measured live on Dec 22, 2026 by running 3 identical prompts (`PulseDesk AI`, `FinLedger`, `ClinicSync`) through a standalone `SN4` call without web grounding versus the full SubMesh pipeline ([Raw Ledger](./data/single_llm_baseline.json) | [Full Benchmark](./docs/BENCHMARK.md)):

| Scenario | Single-LLM Latency & URLs | Single-LLM Live HTTP-200 | SubMesh Latency | SubMesh Verified HTTP-200 |
| --- | --- | --- | --- | --- |
| PulseDesk AI | 6.1s (0 URLs) | 0 / 0 (no sources) | 33.0s | 6 / 6 (100%) |
| FinLedger | 5.5s (5 URLs) | 2 / 5 (HTTP 403, 403, 404) | 19.4s | 6 / 6 (100%) |
| ClinicSync | 4.9s (0 URLs) | 0 / 0 (no sources) | 29.7s | 6 / 6 (100%) |
| **Total** | **avg 5.5s (5 URLs)** | **2 / 5 (2 empty, 3 failed/unverified)** | **avg 27.4s** | **18 / 18 (0 failed)** |

### Live 6-Scenario Multi-Subnet Scoreboard ([Full Ledger](./docs/BENCHMARK.md))

Measured live on Dec 22, 2026 across 6 distinct industry prompts (`PulseDesk AI`, `KavaFlow`, `FinLedger`, `ShipGuard`, `ClinicSync`, `FleetVolt`) using real `SN4` + `SN118` inference and HTTP-200 verified Public Web search (`$0.001796` total measured cost, `28.7s` average latency):

- **6/6 Grounded:** Every run retrieved `6` live HTTP-200 verified sources (`2` to `6` directly cited in `cited_urls`).
- **4/6 Dual-AI Arena + 2/6 Honest Single-Subnet Isolation:** `SN4` won `PulseDesk AI` (`91.9` vs `52.0`), `ClinicSync` (`83.1` vs `78.2`), and `FleetVolt` (`89.5` vs `85.7`); `SN118` won `FinLedger` (`87.8` vs `86.3`). In `2` runs (`KavaFlow`, `ShipGuard`), `SN118` returned an empty completion after retry and SubMesh logged the failure openly while `SN4` completed the brief.

### Why SubMesh Beats a Single Centralized Prompt (5-Scenario Verification)

Across 5 startup launch scenarios (`PulseDesk AI`, `KavaFlow`, `FinLedger`, `ShipGuard`, `ClinicSync`) tested in our automated suite and live showcase:

| Engineering & Decision Dimension | Single Centralized AI Call | SubMesh Multi-Subnet Engine |
| --- | --- | --- |
| **Hallucinated `cited_urls` Prevention** | Unchecked (can invent Product Hunt / blog URLs) | `5/5` blocked (`_reconcile_brief_cited_urls` enforces verified `signals` only) |
| **Unverified URLs Inside Strategy** | No penalty or detection | Automatic score deduction in `score_arena_strategy` |
| **Narrow Score Margin Honesty** | Forces a single opinion | Declares `Near-Tie` whenever two subnets score within `1.5` points |
| **Provider Outage / HTTP 500 Recovery** | Workflow halts on single endpoint failure | Automatic multi-hop failover across `SN4 -> SN118 -> SN64 -> SN19` |
| **Cost & Chain Transparency** | Flat black-box estimate | Exact `Actual / Estimated / Unknown` split + `SN19` Finney block anchor |

---

## Target Market & Go-To-Market Plan

- **Who Buys First:** Early-stage SaaS founders, lean product teams, and Web3 growth agencies launching campaigns under $5,000/mo budgets who need fast competitor gaps and launch assets without agency retainers.
- **Pricing & Unit Economics:**
  - **Free Tier:** Offline Demo Preview, keyless Bittensor Finney RPC diagnostics, SN64 model catalog, and captured live showcases.
  - **Pro Workspace ($29/mo):** Multi-subnet orchestration, unlimited Arena comparisons, white-label PDF/HTML briefs, and usage ledger exports.
  - **Team Credits ($99/mo + metered SN22/SN64/SN118 spend):** Shared workspace seats and funded Gamma/inference credits billed transparently with zero hidden markup.
- **Distribution Channels:** Founder-led teardown threads on X, Bittensor ecosystem community showcases, and direct product trials via [submesh-bittensor.streamlit.app](https://submesh-bittensor.streamlit.app/).

---

## 90-Second Demo Walkthrough

1. **Zero-Key Instant Preview (20s):** Open **Intelligence Studio**, keep the sample preset (`KavaFlow`), or click **Load Live Showcase (SN4 + SN118)** to inspect a real captured live run (`PulseDesk AI`) with zero API setup.
2. **Inspect Multi-Subnet Evidence & Execution Graph (25s):** Review the top 4 status cards, Execution Graph showing each subnet node and latency, target personas, and download the complete **PDF**, **HTML**, or **Markdown** brief.
3. **Compare Subnets in the Arena (20s):** Open **Subnet Arena** to inspect the 5-axis radar chart and per-subnet strategy scorecards (`SN4` vs `SN118`).
4. **Verify Live Chain & Gamma Activity (25s):** Open **Network & Health** and click **Run Reachability & Balance Ping**, **Query Taostats Gamma Analytics & Service URLs**, and **Fetch Live Finney Block & SN64 Models (Free)**.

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
# Add any available keys in .env or inside Settings & Keys in the app UI
streamlit run app.py
```

Keyless **Finney Mainnet RPC**, **SN64 Live Model Catalog**, **Offline Demo Preview**, and **Load Live Showcase (SN4 + SN118)** work right after installation with zero API keys required.

---

## Automated Tests & CI

Verified locally on Python 3.14 and via GitHub Actions (`ubuntu-latest`, Python 3.12):
- **71/71 unit & invariant tests passing (`pytest -v`)** covering HTTP `401/429/500`, empty-completion/malformed-JSON/timeout retry, 3-hop failover (`SN4 -> SN118 -> SN64`), zero-cost DeSearch `/desearch/balance` health checks, automatic SN22 readiness gating, HN/GitHub freshness tiers (`Very Fresh`, `Recent`, `Aging`, `Historical`, `<= 540d` exact boundaries), anecdote domain exclusion, `commercial`/`oss`/`community` source labels, 10-minute public web caching, relevance & HTTP `200..399` filtering, SN19 Blockmachine chain anchor isolation (`distinct_live_netuids == [4, 118]`), Chutes token-rate estimated pricing, JSON repair retry, P0 evidence guard, strict `cited_urls` vs `related_urls` reconciliation against verified signals, Arena near-tie guard, score bounds & unverified-URL penalty, single-key Live Arena guard, Taostats `/v1/gamma/services` + `/v1/gamma/service-urls` normalization, Pydantic `DesearchResponse` compatibility, SVG/HTML XSS escaping, **strictly verified fresh grounded `showcase_run.json` (`6/6` fresh non-anecdote URLs, `evidence_support 26.5/30`)**, `benchmark_runs.json` ledger validation, and complete Markdown/HTML/PDF exports.

```bash
pytest -v
```

---

## Documentation & Roadmap

- [Project Proposal (Checkpoint #1)](./docs/PROPOSAL.md)
- [Pitch Deck (8-Slide Overview)](./docs/PITCH_DECK.md)
- [HackQuest Submission Copy & Checklist](./docs/HACKQUEST_SUBMISSION.md)
- **Dec 8 to Dec 13, 2026:** Core Python architecture, Multi-Subnet Router, Obsidian SaaS Command Center UI, initial CI suite.
- **Dec 14 to Dec 19, 2026 (Checkpoint #2 & Initial Submission):** Live SN4 and SN118 verification, SN22 zero-cost balance check, 3-way cost accounting, Taostats Gamma URL explorer, hosted live app (`submesh-bittensor.streamlit.app`), 2m 26s walkthrough video, Pitch Deck, and initial HackQuest submission.
- **Dec 20 to Jan 12, 2027 (Final Judging Polish):** Grounded zero-cost showcase refreshed with `6/6` HTTP-verified commercial & OSS URLs `<= 540d` old (`$0` out-of-pocket, `$0.0002` measured, `6/6` directly cited in `cited_urls`), 6-scenario live empirical benchmark (`docs/BENCHMARK.md`, `6/6` grounded, `$0.001796` total), strict `cited_urls` vs `related_urls` integrity lock, freshness tier badges, Arena 1.5-pt near-tie guard & unverified-URL penalty, honest `2 Live AI Subnets + SN19 Chain Anchor` framing, 10-minute public web cache, 3-attempt empty/5xx retry + short timeout retry, `71/71` CI tests, keep-alive polling fix, Streamlit Secrets live, updated GitHub metadata, refreshed screenshots, separate executive pitch & demo videos, and HackQuest Checkpoint #5.

---

## License

Licensed under the [MIT License](./LICENSE).
