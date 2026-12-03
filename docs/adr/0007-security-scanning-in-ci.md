# ADR 0007: Scan code and dependencies for known security problems in CI

**Status:** Proposed, 3 December 2026

## Context

The protections built so far (parameterised queries, server side belief, delete my data, logs without personal data) each have tests that prove they work against the attack they were built for. Nothing checked for unsafe patterns nobody had thought to test, and nothing would notice if a library we depend on had a published vulnerability. OWASP lists Vulnerable and Outdated Components as A06 of its Top 10 (2021), and the NCSC secure development guidance asks for dependencies to be tracked and patched. A vulnerability can be published against a library while our own code stays the same, so a check that runs only when we push is not enough.

Our requirements use lower bounds (`scikit-learn>=1.4`), so pip installs the newest release, but anyone installing on a machine that already has an older release can end up on the lowest version the range allows.

## Decision

* **bandit** (static analysis for Python security problems) scans `app`, `research` and `tools` on every push and pull request. Any finding of any severity fails the build. Tests are left out, because they use `assert` and open local URLs on purpose. A finding is fixed in the code where possible; `# nosec` is a last resort and would need a written reason next to it.
* **pip-audit** checks every requirements file against the Python Packaging Advisory Database and OSV, twice: at the newest versions pip would install, and at the oldest versions the ranges allow (`tools/lowest_versions.py` turns `>=` into `==` for that run). A requirement without a lower bound stops the build, because its oldest version cannot be audited.
* The scans also run **every Monday**, so a vulnerability published after the last push still turns the build red.
* **Dependabot** proposes upgrades for both requirements folders, the pinned scanners and the GitHub Actions used by the workflows. Monthly, with all updates for one folder grouped into one pull request and at most one open per folder, so a single reviewer is not flooded. Dependabot alerts and security updates, which are not tied to that schedule, have to be switched on by the repository owner under Settings, Code security; the configuration file alone does not do it.
* The scanner versions are **pinned** in `requirements-security.txt`, so a new bandit release cannot fail a build on its own; Dependabot proposes the upgrade as a reviewable change.
* Both workflows get **read only** access to the repository (`permissions: contents: read`), so a compromised step cannot push code or change releases.
* A test fails if a requirements file is added without a pip-audit entry or a Dependabot folder, if a bandit check is skipped, or if a workflow loses its read only permission.

## What the first run found

* bandit reported one medium finding (B608, possible SQL injection) in `storage.delete_shopper`, which built three `SELECT COUNT(*)` queries with an f string. The table names came from a fixed tuple, so it was not exploitable, but the queries are now written out in full instead of suppressing the warning: the code no longer has a pattern a reviewer has to reason about.
* pip-audit found PYSEC-2024-110 (CVE-2024-5206) in scikit-learn 1.4, the lowest version our ranges allowed: `TfidfVectorizer` keeps every token it was trained on in its `stop_words_` attribute. Our vectoriser is trained on catalogue text only and never saved, so the practical risk was low, but the floor is now `scikit-learn>=1.5`, the fixed release. Auditing only the newest versions would not have found this.

## Consequences

* A known flaw in our code or our dependencies shows up as a failed check on the pull request, which is where review happens.
* The Monday run can fail without any change from us. That is the point, but it means a red build on main is not always caused by the last merge; the run log says which package and advisory.
* Dependabot pull requests join the review queue. Their branches start with `dependabot/`, so they are easy to tell apart from feature work.
* bandit finds patterns, not proof. It cannot see that a value is safe because of where it came from (the first finding was a false alarm in that sense), and it misses logic flaws such as the database download in #17. It adds to code review and the attack tests; it does not replace them.
* pip-audit only knows published advisories. A flaw nobody has reported yet passes.

## Alternatives considered

* **Run the scanners by hand before each release.** Rejected: it depends on someone remembering, and leaves no record a reviewer can see.
* **Pin every dependency to an exact version with hashes (a lock file).** Stronger supply chain protection and a reproducible install, but it changes how the app is installed and means a monthly pull request for every new release of numpy or pandas. Kept as a next step for a pilot; for the prototype, auditing both ends of each range covers the gap that matters.
* **Safety, Snyk or GitHub CodeQL** instead of pip-audit and bandit. Safety's free database is delayed and Snyk needs an account and a token stored as a secret. CodeQL finds more, including data flow problems that bandit misses, and is a sensible next step; it was not chosen first because its results are harder to read and explain line by line than bandit's.
* **Suppress the bandit finding with `# nosec B608`.** Rejected: rewriting removed the pattern in three lines, and a suppression has to be trusted by every later reader.
* **Pin actions to commit hashes** (for example `actions/checkout@<hash>`) rather than tags. Stronger, since a tag can be moved by whoever controls the action, and Dependabot can keep hashes up to date. Not done in this change, recorded as a next step.
