# SubMesh — Working Prototype Summary (Checkpoint #2)

**Hackathon:** 2026 Bittensor Global Hackathon (HackQuest)  
**Track:** Track 3 — Build with Bittensor Subnets  
**Repository:** https://github.com/GPOLNFT/submesh  
**CI Status:** 19/19 automated `pytest` checks passing on GitHub Actions (`ubuntu-latest`, Python 3.12)

---

## 1. One-Sentence Overview
**SubMesh** turns one business question into a verified, ready-to-share action plan by comparing independent Bittensor AIs side-by-side (`SN4` + `SN118`) and recording full provenance, speed, and cost telemetry.

---

## 2. Live Bittensor Integrations Verified in Prototype

1. **SN4 — Sybil Hub / Targon (`api.hub.sybil.com/v1`, `deepseek-ai/DeepSeek-V4.1-Flash-1017`):**
   - Verified `HTTP 200` live inference (~931 ms) for strategic brief synthesis and parallel Arena comparison.
2. **SN118 — HeyDitto (`router.heyditto.ai/v1`, `deepseek/deepseek-v4.1-flash-1214` & `google/gemini-nano-banana-2.1`):**
   - Verified `HTTP 200` live Arena text inference **with exact `usage.cost` USD extraction** + live **multimodal campaign visual generation**.
3. **Taostats Gamma Discovery & Public Finney Mainnet RPC:**
   - Live on-chain Gamma service inspection (`24` published Gamma services via `/v1/gamma/services`) and keyless Finney block/peer telemetry (`https://bittensor-finney.api.onfinality.io/public`), plus live SN64 Chutes model catalog inspection.
4. **Optional Funded Expansion (`SN22` DeSearch, `SN64` Chutes, `SN19` Nineteen):**
   - Connectors and strict P0 Evidence Guard implemented and unit-tested; ready to activate immediately with account credits without masking unpaid `402` errors.

---

## 3. Core Prototype Capabilities Working End-to-End

- **Multi-Subnet Failover Router (`subnets/router.py`):** Automatic timeout/error failover across independent inference subnets + 1-shot JSON Schema Repair retry.
- **Subnet Arena & 5-Axis Radar (`pipeline/scoring.py`):** Parallel execution across two independent Bittensor subnets with transparent heuristic scoring (Evidence, Problem Solving, Actionability, Audience Fit, Originality) and animated SVG Execution Graph.
- **3-Way Cost & Audit Ledger (`pipeline/schemas.py`):** Strictly separates `Actual`, `Estimated`, and `Unknown` costs per subnet call.
- **Exportable Briefs (`pipeline/report.py`):** One-click **Unicode PDF**, **HTML**, and **Markdown** exports with full telemetry and explicit `UNGROUNDED` labeling whenever live web search is skipped/unavailable.
- **Automated Testing & QA:** `19/19` unit tests passing in CI + verified live browser QA across all UI views.

---

## 4. Next Steps Toward Final Submission (Jan 12, 2027)

- Fund or integrate an active live web-search signal layer (`SN22` DeSearch) for full end-to-end grounded 3+ subnet bonus runs.
- Run final latency & cost benchmark comparison across centralized vs. multi-subnet routes.
- Record 2–3 minute live product walkthrough video and finalize HackQuest submission.
