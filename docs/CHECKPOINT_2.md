# SubMesh: Checkpoint #2 Prototype Summary

Hackathon: 2026 Bittensor Global Hackathon (HackQuest)
Track: Track 3 (Build with Bittensor Subnets)
Repository: https://github.com/GPOLNFT/submesh

## What SubMesh Solves
When builders ask a single AI tool for a product or launch strategy, they usually get one generic answer with no way to verify sources or compare alternatives. SubMesh lets a user enter one business question, runs independent Bittensor AI subnets side by side, scores the results transparently, and exports a clean action brief in PDF, HTML, or Markdown.

## What Is Working Today
1. **Live Multi-Subnet Inference and Comparison (SN4 and SN118):**
   SubMesh connects live to Sybil Hub on Subnet 4 and HeyDitto on Subnet 118. In Arena mode, both subnets answer the same business prompt in parallel and are scored on evidence support, problem solving, actionability, audience fit, and originality.
2. **Live Campaign Visual Generation (SN118):**
   From the generated strategy, SubMesh creates a campaign visual using live multimodal inference on Subnet 118.
3. **Automatic Backup Routing and Honest Failure Handling:**
   If one inference subnet fails or times out, SubMesh switches automatically to a backup subnet. If live web search on Subnet 22 (DeSearch) has no balance or fails, SubMesh stops instead of faking sources, unless the user explicitly enables evidence-free mode.
4. **On-Chain Discovery and Cost Transparency:**
   The Network & Health tab checks real endpoint reachability, fetches live Bittensor Finney block status, lists live Subnet 64 models, and queries on-chain Gamma services through Taostats. Every run logs response speed and separates actual reported costs from unknown costs.
5. **Testing and Quality Checks:**
   The codebase includes 19 automated pytest checks running on GitHub Actions CI, and the Streamlit workspace has been verified end to end in a live browser.

## Next Steps Before Final Submission (Jan 12, 2027)
- Run a full end-to-end grounded workflow with live Subnet 22 web search alongside Subnet 4 and Subnet 118.
- Record a 2 to 3 minute product walkthrough video and finalize the HackQuest submission.
