# SubMesh

**Decentralized Multi-Subnet Intelligence & Campaign Studio on Bittensor**

> Built for the **2026 Bittensor Global Hackathon (HackQuest)** — Track 3: *Build with Bittensor Subnets*

SubMesh transforms a single business or product prompt into an evidence-backed market intelligence and campaign package by orchestrating **genuinely distinct Bittensor Subnets** with reliable cross-subnet routing, automatic failover, side-by-side benchmarking (*Subnet Arena*), and live execution telemetry.

---

## Why SubMesh?

Most AI applications rely on a single centralized model with stale training data and opaque reliability. SubMesh demonstrates why Bittensor's specialized subnet ecosystem matters in practice:

1. **Live Decentralized Intelligence (`SN22` — DeSearch / Datura):** Grounds every strategy in real-time Web, X (Twitter), and Reddit signals rather than static model weights.
2. **Multi-Subnet Inference & Failover Routing (`SN64` — Chutes & `SN19` — Nineteen):** Routes reasoning and content generation across independent inference subnets with timeout protection, automatic fallback, and side-by-side *Subnet Arena* comparison.
3. **Generative Visuals (`SN18` — Corcel / Cortex.t):** Generates campaign hero visuals from the synthesized brief.
4. **Transparent Execution Telemetry & V498 Service Discovery:** Every run produces a verifiable execution ledger (`netuid`, latency in ms, primary vs. fallback path) alongside an On-Chain Service Explorer powered by Taostats Gamma APIs and `bt.services.discover()` (on Linux/WSL).

---

## Architecture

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
[3. Generative Visuals Stage] ─► Corcel (SN18 / flux-1-schnell)
        │
        ▼
[4. Validation & Report Export]
   - Pydantic structured schemas
   - Execution Telemetry Ledger (netuid, latency, primary/fallback)
   - One-click HTML / Markdown report download
   - On-Chain Gamma & `bt.services.discover()` Service Explorer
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
# Add your subnet API keys in .env (or enter them in the Streamlit sidebar)
streamlit run app.py
```

Running without API keys automatically activates **Demo Simulation Mode** (clearly badged in UI and telemetry) so you can inspect the full multi-subnet workflow immediately.

---

## Running Tests

```bash
pytest -v
```

---

## Documentation

- [Project Proposal (Checkpoint #1)](./docs/PROPOSAL.md)

---

## Roadmap

- **Dec 8 – Dec 13, 2026:** Core Python setup, live subnet API/SDK verification (`SN22`, `SN64`, `SN19`), Multi-Subnet Router + Pydantic schemas, initial Streamlit UI.
- **Dec 14 – Dec 22, 2026 (Checkpoint #2):** Working end-to-end multi-subnet prototype, Execution Telemetry ledger, Subnet Arena mode, Gamma service explorer.
- **Dec 23 – Jan 3, 2027:** Visual generation polish, report exports, reliability hardening.
- **Jan 4 – Jan 12, 2027 (Final Submission):** End-to-end testing, polished UI & documentation, 2–3 minute live demo video, final HackQuest submission.

---

## License

MIT
