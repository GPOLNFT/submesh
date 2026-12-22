# HackQuest Project & Checkpoint #5 Submission Copy

Use these ready-to-paste fields when editing **SubMesh** on HackQuest (`https://www.hackquest.io/projects/SubMesh`) after signing in.

## 1. Project Identity Fields

- **Project Name:** `SubMesh`
- **Track:** `Build with Bittensor Subnets (Track 3)`
- **Tagline / One-Liner:**
  `Ask one business question and get an action plan backed by live market sources, side-by-side Bittensor AI comparisons, and backup routing.`
- **GitHub Repository:** `https://github.com/GPOLNFT/submesh`
- **Tech Stack Tags:** `Python`, `Streamlit`, `Bittensor`, `Pydantic`, `HTTPX`
- **Project Logo File to Upload:** `docs/branding/submesh-logo.png`
- **Demo Video File to Upload:** `docs/demo/submesh_demo.mp4` (117.6s walkthrough MP4)
- **Pitch Video File to Upload:** `docs/demo/submesh_pitch.mp4` (82.4s executive pitch MP4)

---

## 2. Project Overview / Description

Launching a product or campaign is tough when single AI chatbots guess without real sources, give no second opinion, and break if one provider slows down.

SubMesh solves this in one workspace. You enter a business challenge, target customers, and launch stage. SubMesh then coordinates specialized AI services on Bittensor instead of relying on a single vendor:

1. **Live Market Proof (`SN22` DeSearch):** Gathers real web, X, and Reddit insights when funded, and pauses safely rather than inventing sources if web search is unavailable.
2. **Side-by-Side Comparison (`SN4` Sybil Hub vs `SN118` HeyDitto):** Sends your challenge to two independent Bittensor AIs at the same time and scores both strategies across clarity, actionability, audience fit, and source support so you can see why one strategy wins.
3. **Automatic Backup Switching:** If a subnet times out or fails, SubMesh switches cleanly across configured backup routes (`SN4 -> SN118 -> SN64 -> SN19`) so teams never hit a dead screen.
4. **Honest Diagnostics & Shareable Exports:** Every run records exact speed, cost accounting (`Actual / Estimated / Unknown`), live Finney RPC block checks, and Taostats Gamma analytics, and exports clean **PDF**, **HTML**, and **Markdown** briefs ready for teams or investors.

---

## 3. Checkpoint #5 Update Text

Checkpoint #5 adds empirical multi-run proof, strict citation integrity, and operational hardening:

- **6-Scenario Live Empirical Scoreboard (`docs/BENCHMARK.md`):** Measured live across 6 distinct industries (`PulseDesk AI`, `KavaFlow`, `FinLedger`, `ShipGuard`, `ClinicSync`, `FleetVolt`) using real `SN4` + `SN118` inference and HTTP-200 verified Public Web search (`6/6` grounded, `4/6` dual-AI Arena completed, `2/6` `SN118` empty-completion failures logged openly while `SN4` completed the brief, `$0.001796` total cost).
- **3-Scenario Single-LLM Baseline (`data/single_llm_baseline.json`):** Single-LLM emitted `5` URLs (`2/5` HTTP-200 verified, `2` empty runs, `3` failed/unverified URLs at `5.5s` avg) vs SubMesh `18/18` (`100%`) HTTP-200 verified & cited (`27.4s` avg), plus `SN19 FREE RPC` sidebar status.
- **Strict Citation Integrity & Freshness Tiers:** Separated directly cited `cited_urls` from backup `related_urls` across Markdown/HTML/PDF exports, and added dynamic freshness tier badges (`VERY FRESH`, `RECENT`, `AGING`, `HISTORICAL`, `STALE / UNDATED`).
- **Arena <= 1.5-pt Near-Tie Guard & Unverified-URL Penalty:** Prevents claiming a decisive winner when two subnets score within `<= 1.5` points, and deducts points for unverified URLs outside retrieved signals.
- **71/71 Automated CI Tests:** Expanded `tests/test_invariants.py` and `tests/test_router.py` covering all freshness boundaries, exact `1.5`-pt Near-Tie boundary, URL scheme safety, XSS escaping, retry recovery, and benchmark ledger validation.
- **Separate Executive Pitch & Demo Videos:** Distinct `submesh_pitch.mp4` (82.4s) and `submesh_demo.mp4` (117.6s) assets uploaded alongside 4 refreshed UI screenshots.

---

## 4. Streamlit Community Cloud Deploy Steps (`https://share.streamlit.io/`)

1. Sign in with GitHub at `https://share.streamlit.io/`.
2. Click **Create app** -> select repository **`GPOLNFT/submesh`**, branch **`main`**, main file **`app.py`**.
3. Open **Advanced settings -> Secrets** and paste your keys from `.env` in TOML format (`SYBIL_API_KEY = "..."`, `HEYDITTO_API_KEY = "..."`, `TAOSTATS_API_KEY = "..."`, etc.).
4. Click **Deploy** and copy the resulting `.streamlit.app` link into the HackQuest **Live App URL** field and `README.md`.
