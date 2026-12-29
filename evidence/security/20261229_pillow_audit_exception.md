# Accepting one Pillow advisory with a reason and a review date (issue #34)

Date: 29 December 2026. Decision: [ADR 0008](../../docs/adr/0008-accept-a-known-vulnerability-only-with-a-reason-and-a-review-date.md).

## 1. The failure

The scheduled security run on main on 28 December 2026 failed in the job `pip-audit research/backtest/requirements.txt`, and every push after it failed the same way. No code had changed: an advisory was published.

```
$ pip-audit -r research/backtest/requirements.txt
Found 1 known vulnerability in 1 package
Name   Version ID              Fix Versions
------ ------- --------------- ------------
pillow 13.0.0  CVE-2026-137940
```

The empty Fix Versions column means no fixed release exists.

## 2. Why the flaw cannot be reached here

* Advisory (GHSA-rr9w-vmjp-9cg9): `ImageMath` integer divide and modulo crash the process on the smallest 32 bit integer divided by minus one, a value a crafted TIFF can supply. Impact: denial of service for an application that runs that arithmetic on untrusted images.
* Pillow is installed only because matplotlib depends on it. It is not in `app/requirements.txt`, so the shopper facing app never installs it.
* A search of the installed matplotlib 3.11.2, pandas and scikit-learn packages and of this repository found no use of `ImageMath`:

```
$ grep -rln ImageMath site-packages/matplotlib site-packages/pandas site-packages/sklearn
(no output)
```

* The research code only writes charts drawn from our own backtest results (`research/backtest/charts.py`, `fig.savefig`). It never opens an image from anyone else.

## 3. Why an older Pillow is not the answer

```
$ pip-audit -r req.txt --no-deps      # pillow==12.3.0
pillow 12.3.0  CVE-2026-128067     13.0.0
pillow 12.3.0  CVE-2026-128066     13.0.0
pillow 12.3.0  CVE-2026-137940
```

The previous release has the same flaw and two more.

## 4. After: one advisory accepted for one file

```
$ flags=$(python tools/audit_exceptions.py research/backtest/requirements.txt)
$ echo $flags
--ignore-vuln CVE-2026-137940
$ pip-audit -r research/backtest/requirements.txt $flags
No known vulnerabilities found, 1 ignored

$ flags=$(python tools/audit_exceptions.py app/requirements.txt)
$ echo "'$flags'"
''
$ pip-audit -r app/requirements.txt $flags
No known vulnerabilities found
```

Any other advisory, in this file or another, still fails the build.

## 5. The exception expires

Run as if it were 1 February 2027, the day after the review date:

```
CVE-2026-137940 was due for review on 2027-01-31: check for a fixed release, then remove the exception or set a new date in the ADR
exit code 1
```

In CI this stops every pip-audit job, because GitHub runs each step with `bash -e`.

## 6. The tests catch a weakened setup

`tools/tests/test_audit_exceptions.py` (11 tests). Each change below was made on purpose, the tests were run, and the change was undone.

| Change made on purpose | Result |
| --- | --- |
| Review date check removed from `check` | 3 tests fail |
| Exception applied to every requirements file instead of the one named | 1 test fails |
| Review date in the CSV no longer matches the ADR | 1 test fails |
| Oldest version audit run without the flags | 1 test fails |

The design documentation test from PR #32 also failed until this ADR had a row in `docs/design/change_log.md`, which is that test doing its job.
