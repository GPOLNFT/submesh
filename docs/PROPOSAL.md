# SubMesh — Project Proposal (Checkpoint #1)

**Hackathon:** 2026 Bittensor Global Hackathon (HackQuest)  
**Track:** Track 3 — Build with Bittensor Subnets  
**Tagline:** Decentralized multi-subnet intelligence and campaign studio with reliable cross-subnet routing, automatic fallback, and live execution telemetry.  

---

## 1. Problem & Proposed Solution

### Problem
Founders, startups, and lean marketing teams rely heavily on centralized AI wrappers that suffer from stale training data, single-provider lock-in, and opaque output quality. At the same time, building directly on decentralized AI (Bittensor) is difficult for end-users because specialized capabilities—live search, reasoning, fast inference, and generative media—are fragmented across independent subnets with varying latencies and uptime.

### Proposed Solution
**SubMesh** converts a single business or product prompt into an evidence-backed market intelligence and campaign package by orchestrating multiple specialized Bittensor Subnets inside one reliable workflow.

Instead of relying on a single centralized LLM:
- **Grounded in Live Decentralized Data:** SubMesh queries live web and social signals first so every strategic output is backed by current market discussions and competitor activity.
- **Reliable Cross-Subnet Routing:** A built-in routing layer handles timeouts, retries, and automatic failover across distinct inference subnets.
- **Side-by-Side Benchmarking ("Subnet Arena"):** Users can run critical tasks in parallel across two distinct subnets and compare outputs, latency, and execution status.
- **Transparent Execution Telemetry:** Every generated campaign includes a verifiable execution ledger showing which subnet (`netuid`), role, latency (ms), and routing path (primary vs. fallback) produced each section, exportable as a clean HTML/Markdown/PDF report.

---

## 2. Technical Architecture

SubMesh uses a clean, modular Python architecture optimized for reliability, fast iteration, and transparent subnet observability:

```text
User Prompt (Streamlit UI)
        │
        ▼
[1. Live Intelligence Stage] ──► DeSearch / Datura (SN22)
        │                        (Real-time Web, X & Reddit signals)
        ▼
[2. Multi-Subnet Router] ──────► Primary: Chutes (SN64)
   (Timeout / Fallback / Arena)  Secondary / Failover: Nineteen (SN19)
        │
        ▼
[3. Generative Visuals Stage] ─► Distinct Generative Media Subnet
        │
        ▼
[4. Validation & Report Export]
   - Pydantic structured schemas
   - Execution Telemetry Ledger (netuid, latency, primary/fallback)
   - One-click HTML / Markdown / PDF report download
   - Live `bt.services.discover()` On-Chain Service Explorer (Runtime V498)
```

### Core Components
1. **Frontend Layer (`Streamlit`):** Single-screen workspace for inputting product/business context, triggering multi-subnet workflows, inspecting the live Subnet Execution Ledger, running Subnet Arena comparisons, and exporting finished campaign briefs.
2. **Multi-Subnet Router & Reliability Layer (`Python` + `Pydantic`):**
   - Enforces strict per-subnet timeouts, structured schema validation (`Pydantic`), and automatic failover if a primary subnet endpoint degrades or times out.
   - Tracks per-step execution provenance (subnet name, `netuid`, latency in ms, status, primary vs. fallback path).
3. **Bittensor Integration & Discovery Layer (`Bittensor SDK` + Subnet APIs):**
   - Connects directly to production Bittensor subnet endpoints for live search, inference, and media generation.
   - Integrates Bittensor Python SDK (`bt.services.discover()` introduced in Runtime V498) to inspect on-chain published subnet services and Gamma-compatible OpenAPI specifications.

---

## 3. Bittensor Integration Plan

SubMesh strictly targets **genuinely distinct Bittensor Subnets** (separate `netuid`s, each delivering a unique functional capability—never duplicate endpoints from the same subnet):

1. **Live Web & Social Intelligence — DeSearch / Datura (Subnet 22):**
   - Retrieves real-time web, X (Twitter), and Reddit discussions, competitor positioning, and current market sentiment so outputs reflect live reality rather than static training data.
2. **Deep Reasoning & Campaign Synthesis — Chutes (Subnet 64):**
   - Executes decentralized open-source LLM inference to synthesize live SN22 intelligence into brand positioning, audience personas, and campaign messaging.
3. **High-Speed Parallel Inference & Failover Routing — Nineteen (Subnet 19):**
   - Provides low-latency inference for rapid content variations, parallel "Subnet Arena" benchmarking against SN64, and automatic fallback routing if primary inference times out.
4. **Generative Media / Extended Commodity Layer (4th Distinct Subnet — Target):**
   - Produces campaign visual/media assets from the synthesized brief using a dedicated distinct generative subnet (separate `netuid`), complemented by an interactive On-Chain Service Explorer powered by `bt.services.discover()`.

**Integration Goal:** 3–4 production-verified distinct subnets working end-to-end with zero decorative calls and full execution telemetry.

---

## 4. Initial Roadmap (Dec 8, 2026 – Jan 12, 2027)

- **Dec 8 – Dec 13, 2026 (Core Foundation & First Integrations):**
  - Set up Python project architecture and verify live API/SDK access across SN22, SN64, and SN19.
  - Implement Multi-Subnet Router with timeout/fallback handling and Pydantic schemas.
  - Build the initial Streamlit single-screen workflow.
- **Dec 14 – Dec 22, 2026 (Checkpoint #2 — Working Prototype):**
  - Complete end-to-end 3-subnet workflow with live Execution Telemetry ledger.
  - Add Subnet Arena side-by-side comparison mode and `bt.services.discover()` explorer tab.
  - Publish clean open-source GitHub repository with setup documentation and submit Checkpoint #2.
- **Dec 23, 2026 – Jan 3, 2027 (Iteration & 4th Subnet Expansion):**
  - Integrate a 4th distinct subnet (generative visuals/media).
  - Add one-click exportable HTML/Markdown/PDF campaign reports and harden error/retry handling.
- **Jan 4 – Jan 12, 2027 (Testing, Demo Video & Final Submission):**
  - Run end-to-end reliability tests, polish UI/UX and GitHub README.
  - Record 2–3 minute live demo walkthrough video, prepare concise pitch summary, and submit final deliverables on HackQuest before Jan 12, 2027.
