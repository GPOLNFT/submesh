# SubMesh Pitch Deck (2026 Bittensor Global Hackathon, Track 3)

---

## Slide 1: One Question In. Verified Launch Plan Out.
- **Project:** SubMesh
- **Category:** Track 3, Build with Bittensor Subnets
- **One-Sentence Clarity:** Ask one business question and get a launch strategy backed by live market proof, side-by-side Bittensor AI comparisons, and automatic backup routing.
- **Links:** Live App (`submesh-bittensor.streamlit.app`) | GitHub (`GPOLNFT/submesh`) | Demo Video (`2m 26s`)

---

## Slide 2: The Problem Small Teams Face Today
1. **No Proof Behind AI Claims:** Standard chatbots answer confidently using outdated training weights and rarely stop when search fails.
2. **Single-Model Blind Spot:** Founders only get one response with zero way to compare clarity, audience fit, or actionability before spending money.
3. **Fragile APIs:** When a single AI endpoint rate-limits or hits a paywall, work halts with dead screens.

---

## Slide 3: The SubMesh Solution
SubMesh coordinates specialized Bittensor subnets inside one decision studio:
- **Search & Proof (`SN22` DeSearch):** Pulls live Web, X, and Reddit market signals when funded, with a Strict 402 Guard so it never invents sources.
- **Side-by-Side Comparison (`SN4` Sybil Hub vs `SN118` HeyDitto):** Runs two independent subnets on the exact same brief and scores both across a 5-axis rubric.
- **Multi-Hop Backup Switching:** Sequentially cascades (`SN4 -> SN118 -> SN64 -> SN19` when configured) if any subnet fails or times out.
- **Shareable Deliverables:** Exports complete PDF, HTML, and Markdown briefs with target personas, citations, Arena comparisons, and exact cost/speed logs.

---

## Slide 4: Why Bittensor Subnets Matter Here
SubMesh is not a wrapper around one centralized API:
- Every subnet plays a distinct role: **SN22** for real-time search when funded, **SN4** for confidential inference, **SN118** for multi-model routing & visuals, **SN64** for open-weight serverless inference, and **SN19** for optional low-latency fallback.
- On-chain discovery via **Finney Public RPC** and **Taostats Gamma** (`/v1/gamma/services` + `/v1/gamma/service-urls`) proves real ecosystem demand and live endpoint reachability.

---

## Slide 5: Engineering Verification & Honesty
- **69/69 Automated CI Tests:** Verified locally (Python 3.14) and via GitHub Actions (Python 3.12), enforcing fresh HTTP-200 showcase URLs (`<= 540d`, no anecdote/personal blog domains, explicit `commercial` / `oss` / `community` category labels), strict `cited_urls` vs `related_urls` signal-matching lock, Arena 1.5-pt near-tie guard & unverified-URL penalty, `2 Live AI Subnets (SN4 + SN118)` separated from `SN19 Chain Anchor`, 10-minute public web caching, and empty/malformed-JSON/timeout retry recovery.
- **6-Scenario Live Empirical Scoreboard (`docs/BENCHMARK.md`):** Measured live across 6 industries (`$0.001796` total cost, `28.7s` avg latency): `6/6` grounded with `6` live HTTP-200 URLs each; `4/6` dual-AI Arena completed (`SN4` won 3, `SN118` won 1) while `2/6` logged `SN118` empty-completion failures openly as `SN4` completed the brief.
- **Cost & Score Honesty:** Showcase uses `$0` out-of-pocket (`$0.0009` measured across `3` actual calls, `3` unbilled `unknown` calls). Both Arena AIs share the same `6` sources (`Evidence Support 26.5 = 26.5`), match on `Problem Solving (22.0 = 22.0)` and `Audience Fit (15.0 = 15.0)`, while `SN4` leads `Actionability (+2.0)` and `SN118` edges ahead via `Originality (+2.4)` (`88.5` vs `88.1` -> `Near-Tie` within `1.5` points).
- **3-Way Cost Accounting:** Clearly distinguishes `Actual` provider billing, `Estimated` token-rate pricing (via Chutes `/v1/models`), and `Unknown` costs.
- **Zero-Cost Health Diagnostics:** Uses `GET /desearch/balance` for SN22 so ping checks never burn paid search credits.
- **1-Click Recovery & Showcase:** Unfunded `402` errors offer 1-click continuation on live `SN4 + SN118`, and anyone can inspect a real captured live run with zero API setup.

---

## Slide 6: Who Pays & Business Model
- **Target Customers:** Early-stage founders, indie SaaS startups, and lean marketing agencies managing sub-$5,000/mo launch budgets.
- **Revenue Tiers:**
  - **Free Workspace:** Offline Demo, keyless Finney RPC, SN64 model catalog, and captured live showcases.
  - **Pro ($29/mo):** Multi-subnet orchestration, unlimited Arena comparisons, and PDF/HTML/Markdown exports.
  - **Team Credits ($99/mo + metered spend):** Shared workspaces with metered Bittensor subnet usage billed transparently.

---

## Slide 7: Go-To-Market & Milestones
- **Completed (Dec 8 to Dec 21, 2026):** Core multi-subnet router with retry, Obsidian SaaS UI, verified fresh grounded showcase (`6/6` HTTP-200 sources `<= 540d`, `SN4 + SN118` AI subnets + `SN19` Chain Anchor), auto SN22 gating, Taostats Gamma explorer, Streamlit Cloud live Secrets with 6h keep-alive, `27/27` CI tests, demo video, and HackQuest submission.
- **Optional Future Expansion:** Add funded SN22 and SN64/SN19 LLM credits for deeper proprietary X/Reddit signals and paid inference fallback, and onboard 5 to 10 founder pilot workspaces.

---

## Slide 8: Summary
**SubMesh** makes decentralized AI usable for real business decisions: honest sources, competitive second opinions, automatic failover, and verifiable outputs in under 20 seconds.
