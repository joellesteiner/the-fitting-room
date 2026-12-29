# Evidence

Screenshots and records that support the 002 report. Every item here should be referenced from the report body or an appendix.

## Folders

| Folder | What goes in it | Report section |
| --- | --- | --- |
| `process/` | Project board snapshots, CI runs, pull requests, commit history, releases | Proof of Concept (process, S6) |
| `design/` | Requirements, user stories, diagram versions, before and after comparisons | Proposed Solution (S3) |
| `poc/` | Prototype screens, test runs, model and backtest results | Proof of Concept (S4) |
| `security/` | Attack attempts and their failure, security scan output, risk assessments | Privacy and Security (B3) |
| `ai_use/` | Record of each AI tool used, what it was used for, and how the output was checked | Proof of Concept (GenAI) and AI disclosure |

## Naming

`YYYYMMDD_short_description.png`, for example `20261118_ci_first_green_run.png`.

Dating every file shows the work happening over time, which is the point of the process evidence.

## Before adding a file

* Redact names, emails, student IDs and any other personal information.
* Crop to the part that proves the point.
* Add a row to the log below.

## Log

| Date | File | Shows | Used in |
| --- | --- | --- | --- |
| 18 Nov 2026 | process/20261118_project_board_created.png | Project board set up with all 10 issues in Todo | Proof of Concept, process |
| 18 Nov 2026 | process/20261118_board_after_pr11.png | Issues #1 and #2 moved to Done after PR #11 merged | Proof of Concept, process |
| 19 Nov 2026 | security/20261119_sql_injection_wardrobe.md | Injection payloads against wardrobe storage refused; data intact; tests detect an unsafe rewrite | Privacy and Security, R1 |
| 23 Nov 2026 | security/20261123_tampered_belief_rejected.md | Forged belief accepted before and refused after; made up, tampered and other shoppers' IDs refused; replayed reports stored once | Privacy and Security, R2 |
| 24 Nov 2026 | process/20261124_board_midway.png | #3 and #4 in progress with PRs #13 and #14 linked; #1 and #2 done; six issues to do | Proof of Concept, process |
| 24 Nov 2026 | process/20261124_board_after_pr15.png | #1 to #4 done after PRs #13 and #15 merged; nothing in progress; six issues to do | Proof of Concept, process |
| 24 Nov 2026 | security/20261124_database_download_blocked.md | Whole database and source downloadable before; a stolen shopper ID reused; 404 for every private path after | Privacy and Security, R3 |
| 24 Nov 2026 | design/20261124_before_redesign_*.png | The four step form before the redesign (#19): wardrobe, result, after delivery, phone | Proposed Solution, iteration (5.5) |
| 26 Nov 2026 | security/20261126_delete_my_data.md and security/20261126_delete_my_data_confirmation.png | Body data fields accepted before and refused after; no delete before; delete my data removes every row and the ID from the file bytes; deleted ID refused everywhere | Privacy and Security, R3 |
| 30 Nov 2026 | design/20261130_after_redesign_*.png | The redesigned demo shop: product page, your size, how we worked it out, the not sure state, phone. axe: 8 contrast failures before, none after | Proposed Solution, iteration (5.5); accessibility (B8) |
| 30 Nov 2026 | security/20261130_logs_without_personal_data.md | IP address, email in a query string and crafted paths written to the log before; six fixed fields and no identifiers after; abstentions and errors counted at /api/metrics | Privacy and Security, R3; Proof of Concept, observability |
| 30 Nov 2026 | poc/20261130_cross_brand_examples.md | Every Levi's size translated into ASOS Design, Next and Mango sizes for each fit, with a worked example; 18 of 55 not sure, 11 outside a range | Proof of Concept, AI working |
| 3 Dec 2026 | security/20261203_security_scanning.md | bandit finding fixed in storage; bandit fails on a planted injection; scikit-learn 1.4, still allowed by our ranges, had CVE-2024-5206 and the floor was raised; every requirements file clean at both ends of its range; coverage tests fail when the setup is weakened; CI green | Privacy and Security, R1 and supply chain (OWASP A06); Proof of Concept, CI |
| 13 Dec 2026 | design/20261213_*.png | Architecture and data flow for version 1 (001) and version 2, the recommend and report sequence, and the data model, rendered from the Mermaid sources in docs/design/diagrams | Proposed Solution, architecture (5.3) and iteration (5.5); appendix A2 |
| 14 Dec 2026 | security/20261214_threat_model_attacks.md | Threat model attacks before and after: a negative Content-Length read a 20 MB body, a stalled request held a thread for ever, the Server header named the Python version, a reset connection wrote the client address to the output; all refused or fixed after; cross site preflight refused | Privacy and Security, method and risks (STRIDE, OWASP A04, A05, A09) |
| 14 Dec 2026 | security/20261214_risk_matrix.png and security/risk_matrix.svg | 5 by 5 risk matrix for threats T1 to T16, before mitigation and now, drawn from docs/security/risk_register.csv | Privacy and Security, risk matrix figure |
| 29 Dec 2026 | security/20261229_pillow_audit_exception.md | A Pillow advisory with no fixed release failed every build; why the flaw cannot be reached here; an older Pillow is worse; one advisory accepted for one file with a reason and a review date; the exception fails the build once the date passes; tests fail when the setup is weakened | Privacy and Security, supply chain risk (OWASP A06) and risk acceptance; Proof of Concept, CI |
| 29 Dec 2026 | poc/20261229_cross_brand_shop_page.md and poc/20261229_cross_brand_*.png | Cross brand sizing used from the shop page: a confident answer, not sure and outside the chart; four fields sent and nothing stored; axe clean on 12 screens; tests fail when page and server disagree | Proof of Concept, AI working; accessibility (B8) |
