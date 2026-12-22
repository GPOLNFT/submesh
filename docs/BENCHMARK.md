# SubMesh Empirical Multi-Run Benchmark

Measured live across 6 distinct industry prompts on 2026-12-22 16:17:06 UTC using real SN4 (Sybil Hub) + SN118 (HeyDitto) inference and zero-cost HTTP-200 verified Public Web search (`SN19` chain anchor was not enabled in this batch script).

## Headline Results
- **Grounded Runs:** 6/6 with live HTTP-200 verified sources
- **Dual-Subnet Arena Completion:** 4/6 runs produced independent SN4 and SN118 strategies
- **Near-Tie Guard Triggered:** 0/6 runs within 1.5 points (captured under prior `< 1.5` rule; `FinLedger` at `86.3` vs `87.8`, exact `1.5`-pt gap, triggers `Near-Tie` under the current `<= 1.5` guard)
- **Chain Anchor Verified:** 0/6 runs anchored to live Finney blocks
- **Average End-to-End Latency:** 28.7s
- **Total Measured Cost:** $0.001796 USD across all 6 live runs

## Per-Scenario Ledger (Hits & Failures Reported Openly)

| Scenario | Evidence | Sources | Cited / Related | SN4 | SN118 | Arena Outcome | Latency | Measured Cost | Errors |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PulseDesk AI | verified_live | 6 | 6 / 0 | 91.9 | 52.0 | SN4 (Sybil Hub (Targon)) | 33.0s | $0.000181 (2 unknown) | None |
| KavaFlow | verified_live | 6 | 6 / 0 | 83.4 | N/A | Only SN4 (Sybil Hub (Targon)) succeeded | 30.1s | $0.000000 (2 unknown) | Arena SN118 (HeyDitto) failed: HeyDitto (SN118) returned empty completion text. |
| FinLedger | verified_live | 6 | 6 / 0 | 86.3 | 87.8 | SN118 (HeyDitto) | 19.4s | $0.000601 (2 unknown) | None |
| ShipGuard | verified_live | 6 | 2 / 0 | 88.9 | N/A | Only SN4 (Sybil Hub (Targon)) succeeded | 37.6s | $0.000000 (3 unknown) | Arena SN118 (HeyDitto) failed: HeyDitto (SN118) returned empty completion text. |
| ClinicSync | verified_live | 6 | 6 / 0 | 83.1 | 78.2 | SN4 (Sybil Hub (Targon)) | 29.7s | $0.000484 (2 unknown) | None |
| FleetVolt | verified_live | 6 | 4 / 0 | 89.5 | 85.7 | SN4 (Sybil Hub (Targon)) | 22.6s | $0.000530 (2 unknown) | None |

## Single-LLM Baseline vs SubMesh (3 Live Scenarios, `data/single_llm_baseline.json`)

Measured live on Dec 22, 2026 (`18:00:04 UTC`) by running 3 identical prompts through a standalone `SN4` call (`deepseek-ai/DeepSeek-V4.1-Flash-1017`, no web search, no URL check) versus the full SubMesh workflow:

| Scenario | Single-LLM Latency | Single-LLM Emitted URLs | Single-LLM Live HTTP-200 | SubMesh Latency | SubMesh Verified & Cited HTTP-200 |
| --- | --- | --- | --- | --- | --- |
| PulseDesk AI | 6.1s | 0 URLs | 0 / 0 (no sources) | 33.0s | 6 / 6 (100%) |
| FinLedger | 5.5s | 5 URLs | 2 / 5 (HTTP 403, 403, 404) | 19.4s | 6 / 6 (100%) |
| ClinicSync | 4.9s | 0 URLs | 0 / 0 (no sources) | 29.7s | 6 / 6 (100%) |
| **Total** | **avg 5.5s** | **5 URLs** | **2 / 5 (2 empty runs, 3 failed/unverified)** | **avg 27.4s** | **18 / 18 (0 failed)** |

Raw URL checks saved in `data/single_llm_baseline.json` (`FinLedger` failed URLs: `score.org` HTTP 403, `nfib.com` HTTP 403, `quickbooks.intuit.com` HTTP 404; passed URLs: `xero.com` HTTP 200, `imanet.org` HTTP 200). SubMesh trades ~22s of extra latency for live HTTP-200 verification and dual-subnet comparison.

