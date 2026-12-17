# HackQuest Project & Checkpoint #2 Submission Copy

Use these ready-to-paste fields when editing **SubMesh** on HackQuest (`https://www.hackquest.io/projects/SubMesh`) after signing in.

## 1. Project Identity Fields

- **Project Name:** `SubMesh`
- **Track:** `Build with Bittensor Subnets (Track 3)`
- **Tagline / One-Liner:**
  `Ask one business question and get an action plan backed by live market sources, side-by-side Bittensor AI comparisons, and backup routing.`
- **GitHub Repository:** `https://github.com/GPOLNFT/submesh`
- **Tech Stack Tags:** `Python`, `Streamlit`, `Bittensor`, `Pydantic`, `HTTPX`
- **Project Logo File to Upload:** `docs/branding/submesh-logo.png`
- **Demo Video File to Upload:** `docs/demo/submesh_demo.mp4` (2m 26s, 1440x900 MP4, 10.8 MB)

---

## 2. Project Overview / Description

Launching a product or campaign is tough when single AI chatbots guess without real sources, give no second opinion, and break if one provider slows down.

SubMesh solves this in one workspace. You enter a business challenge, target customers, and launch stage. SubMesh then coordinates specialized AI services on Bittensor instead of relying on a single vendor:

1. **Live Market Proof (`SN22` DeSearch):** Gathers real web, X, and Reddit insights when funded, and pauses safely rather than inventing sources if web search is unavailable.
2. **Side-by-Side Comparison (`SN4` Sybil Hub vs `SN118` HeyDitto):** Sends your challenge to two independent Bittensor AIs at the same time and scores both strategies across clarity, actionability, audience fit, and source support so you can see why one strategy wins.
3. **Automatic Backup Switching:** If a subnet times out or fails, SubMesh switches cleanly across configured backup routes (`SN4 -> SN118 -> SN64 -> SN19`) so teams never hit a dead screen.
4. **Honest Diagnostics & Shareable Exports:** Every run records exact speed, cost accounting (`Actual / Estimated / Unknown`), live Finney RPC block checks, and Taostats Gamma analytics, and exports clean **PDF**, **HTML**, and **Markdown** briefs ready for teams or investors.

---

## 3. Checkpoint #2 Update Text

Checkpoint #2 builds on the initial architecture with live Bittensor subnet execution, transparent comparisons, and zero-dead-end UX:

- Verified live API execution across **SN4 (Sybil Hub)**, **SN118 (HeyDitto)**, **SN64 (Chutes live catalog + token pricing)**, **Taostats Gamma** (`services` + `service-urls`), and keyless **Finney Public RPC**.
- Added **one-click Live Showcase (`SN4 + SN118`)** and **one-click SN22 402 recovery** so every user and judge can test a real run smoothly without hitting paywalls or broken flows.
- Added zero-cost SN22 balance health check (`GET /desearch/balance`), parallel subnet diagnostics, 3-way cost accounting (`Actual / Estimated / Unknown`), and full PDF/HTML/Markdown exports.
- Expanded automated CI tests to **24/24 passing** on GitHub Actions.
- Recorded the **2m 26s narrated walkthrough video** (`docs/demo/submesh_demo.mp4`).

---

## 4. Streamlit Community Cloud Deploy Steps (`https://share.streamlit.io/`)

1. Sign in with GitHub at `https://share.streamlit.io/`.
2. Click **Create app** -> select repository **`GPOLNFT/submesh`**, branch **`main`**, main file **`app.py`**.
3. Open **Advanced settings -> Secrets** and paste your keys from `.env` in TOML format (`SYBIL_API_KEY = "..."`, `HEYDITTO_API_KEY = "..."`, `TAOSTATS_API_KEY = "..."`, etc.).
4. Click **Deploy** and copy the resulting `.streamlit.app` link into the HackQuest **Live App URL** field and `README.md`.
