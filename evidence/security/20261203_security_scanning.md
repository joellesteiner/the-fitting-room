# Security scanning in CI: what it found and proof that it fails on a problem

Date: 3 December 2026. Issue #24. Decision record: [ADR 0007](../../docs/adr/0007-security-scanning-in-ci.md).

Tools: bandit 1.9.4 and pip-audit 2.10.1 (pinned in `requirements-security.txt`), Python 3.13, run from the repository root. Output trimmed to the lines that matter; nothing else was changed.

## 1. bandit on main before this change: one finding

```
$ bandit -q -r app research -x app/tests,research/backtest/tests
Test results:
>> Issue: [B608:hardcoded_sql_expressions] Possible SQL injection vector through string-based query construction.
   Severity: Medium   Confidence: Medium
   CWE: CWE-89 (https://cwe.mitre.org/data/definitions/89.html)
   Location: app/storage.py:197:36
196	        # The table names come from the fixed tuple above, never from the request, so the f string is safe.
197	        counts = {t: conn.execute(f'SELECT COUNT(*) FROM {t} WHERE shopper_id = ?', (shopper_id,)).fetchone()[0]
198	                  for t in tables}
$ echo $?
1
```

Not exploitable (the table names come from a fixed tuple, and the shopper ID is still a parameter), but the f string is the pattern behind real injection flaws. The three queries are now written out in full, with no `# nosec` suppression.

## 2. bandit after: clean

```
$ bandit -r app research tools -x app/tests,research/backtest/tests,tools/tests
Test results:
	No issues identified.
Code scanned:
	Total lines of code: 1092
	Total lines skipped (#nosec): 0
$ echo $?
0
```

## 3. bandit catches a planted injection

A copy of `app/storage.py` outside the repository was changed so `list_fit_reports` glues the shopper ID into the SQL text, the mistake the parameterised queries of #3 prevent. The copy was then scanned on its own:

```
$ bandit storage.py
>> Issue: [B608:hardcoded_sql_expressions] Possible SQL injection vector through string-based query construction.
   Severity: Medium   Confidence: Medium
   Location: ./storage.py:183:8
182	    rows = conn.execute(
183	        "SELECT id, product_id, worn_size, report, created_on FROM fit_reports WHERE shopper_id = '" + shopper_id + "' ORDER BY id").fetchall()
$ echo $?
1
```

Exit code 1 fails the CI job, so a pull request bringing this pattern back would show a red check. (The injection tests from #3 would also fail; the scanner is a second, independent net.)

## 4. pip-audit: the oldest allowed version had a known vulnerability

`app/requirements.txt` on main said `scikit-learn>=1.4`. Auditing the newest versions found nothing, which is what a plain `pip-audit -r` would report:

```
$ pip-audit -r app/requirements.txt
No known vulnerabilities found
```

Auditing the oldest versions the ranges allow:

```
$ python tools/lowest_versions.py app/requirements.txt
scikit-learn==1.4
numpy==1.26
$ pip-audit -r lowest.txt --no-deps --disable-pip
Found 2 known vulnerabilities in 1 package
Name         Version ID             Fix Versions
------------ ------- -------------- ------------
scikit-learn 1.4     PYSEC-2024-110 1.5.0
scikit-learn 1.4     PYSEC-2024-110 1.5.0
```

(pip-audit printed the same advisory twice; it is one vulnerability, CVE-2024-5206, alias GHSA-jw8x-6495-233v.) Description from the advisory: `TfidfVectorizer` in versions up to 1.4.1.post1 stores every token from its training data in the `stop_words_` attribute, which can leak sensitive text if the fitted model is saved or shared. Our vectoriser is fitted on catalogue descriptions only and is never saved, so the risk to shoppers was low. The floor in both requirements files is now `scikit-learn>=1.5`.

## 5. pip-audit after: every file clean at both ends of its range

```
== app/requirements.txt newest
No known vulnerabilities found
== app/requirements.txt oldest
scikit-learn==1.5
numpy==1.26
No known vulnerabilities found
== research/backtest/requirements.txt newest
No known vulnerabilities found
== research/backtest/requirements.txt oldest
pandas==2.1
numpy==1.26
scikit-learn==1.5
matplotlib==3.8
No known vulnerabilities found
== requirements-security.txt newest
No known vulnerabilities found
== requirements-security.txt oldest
bandit==1.9.4
pip-audit==2.10.1
No known vulnerabilities found
```

## 6. Coverage tests fail when the setup is weakened

* Adding `research/modcloth/requirements.txt` without touching the workflow or Dependabot: two failures, `test_every_requirements_file_is_audited_by_pip_audit` and `test_every_requirements_folder_is_watched_by_dependabot`.
* Removing `permissions: contents: read` from `tests.yml`: `test_every_workflow_only_reads_the_repository` fails.

Both changes were undone; 12 tool tests pass.

## 7. CI on the pull request branch

Run 47195365527 of the `security` workflow, 3 December 2026: bandit, three pip-audit jobs (newest and oldest each) and the coverage tests all passed. https://github.com/joellesteiner/the-fitting-room/actions/runs/47195365527

## Limits of this evidence

* The planted injection was scanned locally, not pushed, so CI was not seen failing on it; the exit code that fails the job was.
* bandit did not flag the database download flaw fixed in #17 (checked: the server file from before that fix scans clean, exit 0), because that was a logic error in which folder was served, not a code pattern. Scanners add to code review and the attack tests; they do not replace them.
* pip-audit only reports published advisories.
